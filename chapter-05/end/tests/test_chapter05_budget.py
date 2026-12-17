"""Test budget validation, enforcement, and usage accounting.

Use synthetic measurements and prices to check operation boundaries and
shared model accounting without live API calls or actual billing.

Chapter 5, Section 5.3.
"""
from dataclasses import FrozenInstanceError
from decimal import Decimal

import pytest

from loop_engineering.budget import BudgetSpec, ModelPricing, ResourceUsage
from loop_engineering.loop_contract import LoopContract
from loop_engineering.loop_state import LoopState
from loop_engineering.stopping import StopOutcome
from loop_engineering.task_spec import CompletionRequirement, TaskSpec
from loop_engineering.budget_enforcement import BudgetAccount, BudgetDenied
from loop_engineering.llm.base import ModelError
from loop_engineering.llm.budgeted import BudgetedModel
from loop_engineering.types import ClaimSupportDecision, ModelRequest, Ticket
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.llm.openai_acceptance import OpenAIAcceptanceModel
from loop_engineering.llm.openai_claim_support import OpenAIClaimSupportModel
from loop_engineering.llm.openai_repair import OpenAIRepairModel


def test_budget_is_immutable_and_optional_limits_are_disabled():
    budget = BudgetSpec(10)
    assert budget.max_tokens is None
    assert budget.max_seconds is None
    assert budget.max_cost_usd is None
    with pytest.raises(FrozenInstanceError):
        budget.max_iterations = 20


@pytest.mark.parametrize("kwargs", [
    {"max_iterations": 0},
    {"max_iterations": True},
    {"max_iterations": 1.5},
    {"max_tokens": -1},
    {"max_tokens": False},
    {"max_seconds": float("nan")},
    {"max_seconds": float("inf")},
    {"max_seconds": -1},
    {"max_cost_usd": Decimal("NaN")},
    {"max_cost_usd": Decimal("-0.01")},
    {"max_cost_usd": 0.1},
])
def test_invalid_budget_limits_are_rejected(kwargs):
    with pytest.raises(ValueError):
        BudgetSpec(**({"max_iterations": 10} | kwargs))


def test_zero_optional_limits_are_explicit_limits():
    budget = BudgetSpec(1, 0, 0, Decimal("0"))
    assert budget.max_tokens == budget.max_seconds == budget.max_cost_usd == 0


def test_reported_usage_can_derive_total():
    assert ModelUsage(10, 5).total_tokens == 15


@pytest.mark.parametrize("counts", [
    {"input_tokens": True, "output_tokens": -1},
    {"input_tokens": 4.5, "output_tokens": "3"},
    {"input_tokens": 10, "output_tokens": 5, "total_tokens": 2},
])
def test_unreliable_counts_are_unknown(counts):
    assert ModelUsage.from_counts(counts) == ModelUsage()


def test_total_only_usage_can_support_token_accounting_not_pricing():
    usage = ResourceUsage()
    pricing = ModelPricing(Decimal("1"), Decimal("2"))
    usage.record_model_usage(ModelUsage(total_tokens=50), pricing)
    assert usage.total_tokens == 50
    assert usage.tokens_complete
    assert not usage.input_tokens_complete
    assert not usage.output_tokens_complete
    assert not usage.cost_complete


def test_known_counts_and_prices_accumulate_exact_decimal_estimates():
    usage = ResourceUsage()
    usage.record_model_usage(ModelUsage(100, 50), ModelPricing(Decimal("1"), Decimal("2")))
    usage.record_model_usage(ModelUsage(200, 100), ModelPricing(Decimal("2"), Decimal("4")))
    assert usage.total_tokens == 450
    assert usage.input_tokens == 300
    assert usage.output_tokens == 150
    assert usage.estimated_cost_usd == Decimal("0.001")
    assert usage.tokens_complete and usage.cost_complete


def test_later_known_usage_does_not_erase_unknown_consumption():
    usage = ResourceUsage()
    pricing = ModelPricing(Decimal("1"), Decimal("2"))
    usage.record_model_usage(ModelUsage(), pricing)
    usage.record_model_usage(ModelUsage(10, 5), pricing)
    assert usage.total_tokens == 15
    assert not usage.tokens_complete
    assert not usage.cost_complete


def test_missing_pricing_is_not_free_usage():
    usage = ResourceUsage()
    usage.record_model_usage(ModelUsage(10, 5), None)
    assert usage.tokens_complete
    assert not usage.cost_complete


def test_existing_scripted_model_defaults_to_unknown_usage():
    assert ScriptedLanguageModel([]).reported_usage() == ModelUsage()


@pytest.mark.parametrize("adapter_class", [
    OpenAIClaimSupportModel, OpenAIRepairModel, OpenAIAcceptanceModel,
])
def test_live_adapters_expose_provider_neutral_usage_without_sdk(adapter_class):
    adapter = adapter_class.__new__(adapter_class)
    adapter.last_usage = {"input_tokens": 10, "output_tokens": 2, "total_tokens": 12}
    assert adapter.reported_usage() == ModelUsage(10, 2, 12)
    adapter.last_usage = {}
    assert adapter.reported_usage() == ModelUsage()


# Section 5.3: operation-boundary budget enforcement

class ManualClock:
    """Advance elapsed time without sleeping or depending on machine speed."""

    now = 0.0

    def __call__(self):
        return self.now


class MeteredScript(ScriptedLanguageModel):
    """Supply synthetic measurements for each attempted model call."""

    def __init__(self, decisions, measurements, clock=None, seconds=0):
        super().__init__(decisions)
        self.measurements = iter(measurements)
        self.clock = clock
        self.seconds = seconds
        self.usage = ModelUsage()

    def decide(self, request):
        self.usage = next(self.measurements, ModelUsage())
        if self.clock is not None:
            self.clock.now += self.seconds
        return super().decide(request)

    def reported_usage(self):
        return self.usage


REQUEST = ModelRequest("Check", "Evidence")
DECISION = ClaimSupportDecision("PASS", "Supported")
PRICING = ModelPricing(Decimal("1"), Decimal("2"))


def test_iteration_limit_does_not_block_checks_inside_last_iteration():
    usage = ResourceUsage()
    account = BudgetAccount(BudgetSpec(1), usage)
    account.start_iteration()
    account.start_harness_step()
    model = BudgetedModel(MeteredScript([DECISION], [ModelUsage(10, 5)]), account)
    assert model.decide(REQUEST) == DECISION
    with pytest.raises(BudgetDenied) as error:
        account.start_iteration()
    assert error.value.reason == "ITERATIONS"
    assert usage.iterations_started == usage.harness_steps == usage.model_calls_attempted == 1


def test_all_model_roles_share_token_budget():
    usage = ResourceUsage()
    account = BudgetAccount(BudgetSpec(5, max_tokens=30), usage)
    delegates = [MeteredScript([DECISION], [ModelUsage(10, 5)]) for _ in range(3)]
    maker, claim, acceptance = [BudgetedModel(m, account) for m in delegates]
    maker.decide(REQUEST)
    claim.decide(REQUEST)
    with pytest.raises(BudgetDenied) as error:
        acceptance.decide(REQUEST)
    assert error.value.reason == "TOKENS"
    assert usage.total_tokens == 30
    assert usage.model_calls_attempted == 2
    assert delegates[2].requests == []
    assert acceptance.reported_usage() == ModelUsage()
    assert account.overruns() == ()


def test_token_overrun_preserves_returned_decision():
    usage = ResourceUsage()
    account = BudgetAccount(BudgetSpec(5, max_tokens=10), usage)
    model = BudgetedModel(MeteredScript([DECISION], [ModelUsage(8, 7)]), account)
    assert model.decide(REQUEST) == DECISION
    assert account.overruns() == ("TOKENS",)
    with pytest.raises(BudgetDenied):
        model.decide(REQUEST)
    assert usage.model_calls_attempted == 1
    assert model.reported_usage() == ModelUsage()


def test_missing_usage_blocks_next_call_with_active_token_limit():
    usage = ResourceUsage()
    account = BudgetAccount(BudgetSpec(5, max_tokens=100), usage)
    model = BudgetedModel(MeteredScript([DECISION], [ModelUsage()]), account)
    model.decide(REQUEST)
    with pytest.raises(BudgetDenied) as error:
        model.decide(REQUEST)
    assert error.value.reason == "TOKEN_USAGE_UNKNOWN"
    assert usage.model_calls_attempted == 1


def test_unknown_usage_does_not_block_disabled_limits():
    usage = ResourceUsage()
    account = BudgetAccount(BudgetSpec(5), usage)
    model = BudgetedModel(ScriptedLanguageModel([DECISION, DECISION]), account)
    model.decide(REQUEST)
    model.decide(REQUEST)
    assert usage.model_calls_attempted == 2
    assert not usage.tokens_complete


def test_cost_budget_uses_configured_prices():
    usage = ResourceUsage()
    account = BudgetAccount(BudgetSpec(5, max_cost_usd=Decimal("0.00002")), usage)
    model = BudgetedModel(MeteredScript([DECISION], [ModelUsage(10, 5)]), account, PRICING)
    model.decide(REQUEST)
    assert usage.estimated_cost_usd == Decimal("0.00002")
    with pytest.raises(BudgetDenied) as error:
        model.decide(REQUEST)
    assert error.value.reason == "COST"


def test_active_cost_limit_rejects_missing_pricing_before_call():
    usage = ResourceUsage()
    account = BudgetAccount(BudgetSpec(5, max_cost_usd=Decimal("1")), usage)
    delegate = ScriptedLanguageModel([DECISION])
    with pytest.raises(BudgetDenied) as error:
        BudgetedModel(delegate, account).decide(REQUEST)
    assert error.value.reason == "COST_USAGE_UNKNOWN"
    assert delegate.requests == []
    assert usage.model_calls_attempted == 0


def test_unknown_cost_blocks_next_call_even_with_known_total_tokens():
    usage = ResourceUsage()
    account = BudgetAccount(BudgetSpec(5, max_cost_usd=Decimal("1")), usage)
    model = BudgetedModel(MeteredScript([DECISION], [ModelUsage(total_tokens=20)]), account, PRICING)
    model.decide(REQUEST)
    with pytest.raises(BudgetDenied) as error:
        model.decide(REQUEST)
    assert error.value.reason == "COST_USAGE_UNKNOWN"


def test_elapsed_overrun_is_recorded_and_blocks_further_work():
    clock = ManualClock()
    usage = ResourceUsage()
    account = BudgetAccount(BudgetSpec(5, max_seconds=2), usage, clock=clock)
    model = BudgetedModel(MeteredScript([DECISION], [ModelUsage(10, 5)], clock, 3), account)
    assert model.decide(REQUEST) == DECISION
    assert usage.elapsed_seconds == 3
    assert account.overruns() == ("TIME",)
    with pytest.raises(BudgetDenied) as error:
        account.start_harness_step()
    assert error.value.reason == "TIME"
    assert usage.harness_steps == 0


def test_failed_model_attempt_is_accounted_for():
    usage = ResourceUsage()
    account = BudgetAccount(BudgetSpec(5), usage)
    model = BudgetedModel(MeteredScript([], [ModelUsage(10, 5)]), account, PRICING)
    with pytest.raises(ModelError):
        model.decide(REQUEST)
    assert usage.model_calls_attempted == 1
    assert usage.total_tokens == 15
    assert usage.estimated_cost_usd == Decimal("0.00002")


def test_budget_denial_is_not_a_model_error():
    assert not issubclass(BudgetDenied, ModelError)


@pytest.mark.parametrize("spec, reason", [
    (BudgetSpec(1, max_tokens=0), "TOKENS"),
    (BudgetSpec(1, max_seconds=0), "TIME"),
    (BudgetSpec(1, max_cost_usd=Decimal("0")), "COST"),
])
def test_zero_budget_prevents_delegation(spec, reason):
    usage = ResourceUsage()
    account = BudgetAccount(spec, usage)
    delegate = ScriptedLanguageModel([DECISION])
    with pytest.raises(BudgetDenied) as error:
        BudgetedModel(delegate, account, PRICING).decide(REQUEST)
    assert error.value.reason == reason
    assert not delegate.requests
    assert usage.model_calls_attempted == 0


# Section 5.3: explicit contract and run-state separation

def test_contract_composes_immutable_task_and_budget():
    task = TaskSpec("Explain", (CompletionRequirement("R1", "Explain cause"),))
    budget = BudgetSpec(3, max_tokens=100)
    contract = LoopContract(task, budget)
    assert contract.task is task
    assert contract.budget is budget
    with pytest.raises(FrozenInstanceError):
        contract.budget = BudgetSpec(5)
    with pytest.raises(FrozenInstanceError):
        contract.budget.max_tokens = 200
    with pytest.raises(FrozenInstanceError):
        contract.task.completion_requirements[0].description = "Anything"


@pytest.mark.parametrize("task, budget", [
    (None, BudgetSpec(3)),
    (TaskSpec("Explain", (CompletionRequirement("R1", "Explain cause"),)), None),
])
def test_contract_rejects_invalid_specifications(task, budget):
    with pytest.raises(ValueError):
        LoopContract(task, budget)


def test_each_run_has_independent_resource_state():
    ticket = Ticket("DB-001", "customer_acme", "Explain", "run_001")
    first = LoopState(ticket)
    second = LoopState(ticket)
    first.resources.iterations_started = 1
    first.resources.total_tokens = 20
    assert second.resources.iterations_started == 0
    assert second.resources.total_tokens == 0
    assert first.iteration == second.iteration == 0
    assert second.latest_draft is None
    assert second.completion is None
    assert second.stopping is None


def test_legacy_counter_and_new_resource_counter_are_distinct():
    ticket = Ticket("DB-001", "customer_acme", "Explain", "run_001")
    state = LoopState(ticket, 2)
    assert state.iteration == 2
    assert state.resources.iterations_started == 0


def test_success_outcome_can_record_budget_overrun():
    state = LoopState(Ticket("DB-001", "customer_acme", "Explain", "run_001"))
    state.stopping = StopOutcome("SUCCESS", "All checks pass", budget_overruns=("TOKENS",))
    assert state.stopping.terminal_state == "SUCCESS"
    assert state.stopping.budget_overruns == ("TOKENS",)
    assert state.stopping.budget_reason is None
