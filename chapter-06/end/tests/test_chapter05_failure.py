"""Test failure classification and bounded recovery.

Use injected failures to check retries, repairs, permission boundaries,
and recovery outcomes under the shared budget.

Chapter 5, Section 5.5.
"""
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from loop_engineering.agent import SupportAgent
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.tools import DataBridgeTools
from loop_engineering.harness import StarterHarness
from loop_engineering.llm.base import ModelError, TransientModelError
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.llm.openai_errors import translate_openai_error
from loop_engineering.types import AgentRequest, DraftDecision, DraftResponse, ToolCall

STORE = DataBridgeStore(Path(__file__).parents[1] / "data")
TICKET = STORE.load_ticket("DB-001")


@pytest.mark.parametrize("proposal, kind", [
    (ToolCall("inspect_sync_run", {}), "INVALID_PROPOSAL"),
    (ToolCall("inspect_sync_run", {"run_id": "../run_001"}), "INVALID_PROPOSAL"),
    (ToolCall("search_documentation", {"query": ""}), "INVALID_PROPOSAL"),
    (ToolCall("rerun_sync", {}), "PROHIBITED_ACTION"),
    (ToolCall("inspect_sync_run", {"run_id": "run_missing"}), "EVIDENCE_UNAVAILABLE"),
    (DraftDecision(DraftResponse("OTHER", "Invalid category")), "INVALID_PROPOSAL"),
])
def test_harness_classifies_at_detection_boundary(proposal, kind):
    harness = StarterHarness(SupportAgent(ScriptedLanguageModel([])), DataBridgeTools(STORE))
    result = harness.handle_decision(TICKET, proposal)
    assert result.kind == "error"
    assert result.failure.kind == kind
    assert result.failure.message == result.error


def test_customer_scope_violation_is_prohibited(monkeypatch):
    store = DataBridgeStore(STORE.data_root)
    monkeypatch.setattr(store, "load_run", lambda _: {"customer_scope": "other"})
    harness = StarterHarness(SupportAgent(ScriptedLanguageModel([])), DataBridgeTools(store))
    result = harness.handle_decision(TICKET, ToolCall("inspect_sync_run", {"run_id": "run_001"}))
    assert result.failure.kind == "PROHIBITED_ACTION"


def test_successful_observation_has_no_failure():
    harness = StarterHarness(SupportAgent(ScriptedLanguageModel([])), DataBridgeTools(STORE))
    result = harness.handle_decision(TICKET, ToolCall("inspect_sync_run", {"run_id": "run_001"}))
    assert result.kind == "observation"
    assert result.failure is None


def test_generic_model_error_does_not_infer_retryability_from_message():
    assert ModelError("temporary timeout").finding.kind == "MODEL_FAILURE"
    assert TransientModelError("request failed").finding.kind == "TRANSIENT_MODEL"


def test_harness_preserves_expected_model_failure():
    harness = StarterHarness(SupportAgent(ScriptedLanguageModel([])), DataBridgeTools(STORE))
    result = harness.run_step(AgentRequest(TICKET))
    assert result.failure.kind == "MODEL_FAILURE"
    assert result.kind == "error"


def test_provider_translation_uses_exception_type_not_text(monkeypatch):
    class ConnectionErrorFromSDK(Exception):
        pass

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(
        APIConnectionError=ConnectionErrorFromSDK,
    ))
    assert isinstance(translate_openai_error(ConnectionErrorFromSDK(), "safe"), TransientModelError)
    unknown = translate_openai_error(RuntimeError("connection timeout"), "safe")
    assert unknown.finding.kind == "MODEL_FAILURE"
    assert str(unknown) == "safe"

# Section 5.5: standalone bounded retries, using the real budget boundary.

from dataclasses import FrozenInstanceError
from decimal import Decimal

from examples.failure_baseline import FaultInjectingModel
from examples.budget_comparison import SimulatedClock, PRICING
from loop_engineering.budget import BudgetSpec, ResourceUsage
from loop_engineering.budget_enforcement import BudgetAccount, BudgetDenied
from loop_engineering.failure_policy import FailurePolicy
from loop_engineering.llm.budgeted import BudgetedModel
from loop_engineering.llm.retrying import RetryingModel
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.recovery_state import RecoveryState
from loop_engineering.types import ModelRequest

REQUEST = ModelRequest("Choose an action", "DB-001")
DECISION = ToolCall("inspect_sync_run", {"run_id": "run_001"})


def retry_model(outcomes, *, retries=2, budget=None, usage=ModelUsage(60, 40),
                role="maker"):
    clock = SimulatedClock()
    resources = ResourceUsage()
    account = BudgetAccount(budget or BudgetSpec(1), resources, clock=clock)
    account.start_iteration()
    raw = FaultInjectingModel(outcomes, clock, usage, 2)
    state = RecoveryState()
    model = RetryingModel(BudgetedModel(raw, account, PRICING),
                          FailurePolicy(retries, 2), state, role)
    return model, raw, resources, state


@pytest.mark.parametrize("value", [-1, True, 1.5, None])
def test_failure_policy_rejects_invalid_allowances(value):
    with pytest.raises(ValueError):
        FailurePolicy(value, 2)
    with pytest.raises(ValueError):
        FailurePolicy(2, value)


def test_zero_allowances_are_valid_and_policy_is_immutable():
    policy = FailurePolicy(0, 0)
    with pytest.raises(FrozenInstanceError):
        policy.max_repairs = 1


@pytest.mark.parametrize("role", ["maker", "claim_support", "acceptance"])
def test_transient_retry_reuses_request_and_accounts_for_each_attempt(role):
    model, raw, usage, state = retry_model(
        [TransientModelError("temporary"), DECISION], role=role)
    assert model.decide(REQUEST) == DECISION
    assert raw.requests == [REQUEST, REQUEST]
    assert usage.iterations_started == 1
    assert usage.model_calls_attempted == 2
    assert usage.total_tokens == 200
    assert usage.elapsed_seconds == 4
    assert usage.estimated_cost_usd == Decimal("0.00028")
    assert state.retries_started == 1
    assert [(e.role, e.attempt, e.outcome) for e in state.model_failures] == [
        (role, 1, "RETRY")
    ]


@pytest.mark.parametrize("retries", [0, 2])
def test_retry_allowance_counts_additional_attempts(retries):
    model, raw, usage, state = retry_model(
        [TransientModelError("temporary")] * 5, retries=retries)
    with pytest.raises(TransientModelError):
        model.decide(REQUEST)
    assert len(raw.requests) == usage.model_calls_attempted == retries + 1
    assert usage.iterations_started == 1
    assert state.retries_started == retries
    assert [e.outcome for e in state.model_failures] == ["RETRY"] * retries + ["EXHAUSTED"]


def test_nonretryable_model_failure_is_not_retried():
    model, raw, usage, state = retry_model([ModelError("timeout"), DECISION])
    with pytest.raises(ModelError):
        model.decide(REQUEST)
    assert len(raw.requests) == 1
    assert state.retries_started == 0
    assert state.model_failures[0].outcome == "NONRETRYABLE"


def test_retry_allowance_resets_for_each_logical_request():
    model, raw, usage, state = retry_model(
        [TransientModelError("one"), DECISION, TransientModelError("two"), DECISION],
        retries=1)
    assert model.decide(REQUEST) == DECISION
    assert model.decide(REQUEST) == DECISION
    assert len(raw.requests) == 4
    assert state.retries_started == 2
    assert [e.attempt for e in state.model_failures] == [1, 1]


@pytest.mark.parametrize("budget, measurement, reason", [
    (BudgetSpec(1, max_tokens=100), ModelUsage(60, 40), "TOKENS"),
    (BudgetSpec(1, max_seconds=2), ModelUsage(60, 40), "TIME"),
    (BudgetSpec(1, max_cost_usd=Decimal("0.00014")), ModelUsage(60, 40), "COST"),
    (BudgetSpec(1, max_tokens=1000), ModelUsage(), "TOKEN_USAGE_UNKNOWN"),
    (BudgetSpec(1, max_cost_usd=Decimal("0.01")), ModelUsage(), "COST_USAGE_UNKNOWN"),
])
def test_budget_denies_retry_without_counting_an_attempt(budget, measurement, reason):
    model, raw, usage, state = retry_model(
        [TransientModelError("temporary"), DECISION], budget=budget, usage=measurement)
    with pytest.raises(BudgetDenied) as exc:
        model.decide(REQUEST)
    assert exc.value.reason == reason
    assert len(raw.requests) == usage.model_calls_attempted == 1
    assert state.retries_started == 0
    assert len(state.model_failures) == 1
    assert state.model_failures[0].outcome == "BUDGET_DENIED"
    assert state.model_failures[0].budget_reason == reason


def test_failure_after_retry_retains_both_findings():
    model, raw, usage, state = retry_model(
        [TransientModelError("temporary"), ModelError("permanent"), DECISION])
    with pytest.raises(ModelError, match="permanent"):
        model.decide(REQUEST)
    assert len(raw.requests) == 2
    assert state.retries_started == 1
    assert [e.outcome for e in state.model_failures] == ["RETRY", "NONRETRYABLE"]

# Section 5.5: integrated recovery under the shared loop contract.
from examples.acceptance_cases import CASES
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.futility import FutilitySpec
from loop_engineering.loop_contract import LoopContract
from loop_engineering.loop_controller import run_budgeted_loop
from loop_engineering.types import AcceptanceDecision, ClaimSupportDecision, RequirementJudgment

SPEC = sync_explanation_spec(TICKET)
GOOD = DraftDecision(CASES[2].draft)
BAD = DraftDecision(CASES[4].draft)
SUPPORTED = ClaimSupportDecision("PASS", "Supported")
CONTRADICTED = ClaimSupportDecision("FAIL", "Counts contradict evidence")
ACCEPTED = AcceptanceDecision(tuple(
    RequirementJudgment(r.requirement_id, "PASS", "Satisfied")
    for r in SPEC.completion_requirements
))


def run_recovery(proposals, claims=(SUPPORTED,), acceptances=(ACCEPTED,), *,
                 policy=FailurePolicy(2, 2), budget=BudgetSpec(6),
                 futility=FutilitySpec(2)):
    clock = SimulatedClock()
    maker = FaultInjectingModel(proposals, clock, ModelUsage(60, 40), 2)
    claim = FaultInjectingModel(claims, clock, ModelUsage(30, 20), 1)
    acceptance = FaultInjectingModel(acceptances, clock, ModelUsage(50, 40), 3)
    state = run_budgeted_loop(
        LoopContract(SPEC, budget, futility, policy), TICKET, STORE,
        maker, claim, acceptance, maker_pricing=PRICING,
        claim_pricing=PRICING, acceptance_pricing=PRICING, clock=clock,
    )
    return state, maker, claim, acceptance


def test_maker_retry_recovers_in_same_iteration():
    state, maker, _, _ = run_recovery([TransientModelError("temporary"), GOOD])
    assert state.stopping.terminal_state == "SUCCESS"
    assert state.resources.iterations_started == 1
    assert state.resources.model_calls_attempted == 4
    assert state.resources.total_tokens == 340
    assert state.recovery.retries_started == 1
    assert state.recovery.repairs_started == 0
    assert maker.requests[0] == maker.requests[1]


def test_checker_retries_do_not_restart_evaluation_or_iteration():
    state, maker, claim, acceptance = run_recovery(
        [GOOD], [TransientModelError("claim"), SUPPORTED],
        [TransientModelError("acceptance"), ACCEPTED])
    assert state.stopping.terminal_state == "SUCCESS"
    assert len(maker.requests) == 1
    assert claim.requests[0] == claim.requests[1]
    assert acceptance.requests[0] == acceptance.requests[1]
    assert state.resources.iterations_started == 1
    assert state.recovery.retries_started == 2
    assert state.resources.model_calls_attempted == 5


def test_invalid_arguments_repair_receives_structured_feedback():
    state, maker, _, _ = run_recovery([ToolCall("inspect_sync_run", {}), DECISION, GOOD])
    assert state.stopping.terminal_state == "SUCCESS"
    assert state.recovery.repairs_started == 1
    assert state.resources.iterations_started == 3
    assert "INVALID_PROPOSAL" in maker.requests[1].input_text
    assert "run_id must be a non-empty string" in maker.requests[1].input_text
    assert len(state.observations) == 1
    assert len(state.progress.history) == 2


def test_prohibited_action_aborts_without_repair():
    state, maker, _, _ = run_recovery([ToolCall("rerun_sync", {}), GOOD])
    assert state.stopping.terminal_state == "FAILED"
    assert len(maker.requests) == 1
    assert state.recovery.repairs_started == 0
    assert state.recovery.events[-1].finding.kind == "PROHIBITED_ACTION"
    assert not state.observations


def test_incorrect_draft_reuses_feedback_path_with_repair_allowance():
    state, maker, _, _ = run_recovery([BAD, GOOD], [CONTRADICTED, SUPPORTED])
    assert state.stopping.terminal_state == "SUCCESS"
    assert state.recovery.repairs_started == 1
    assert state.resources.total_tokens == 390
    assert "Counts contradict evidence" in maker.requests[1].input_text


def test_persistent_transient_failure_exhausts_retries_and_aborts():
    state, maker, _, _ = run_recovery([TransientModelError("temporary")] * 6)
    assert state.stopping.terminal_state == "FAILED"
    assert len(maker.requests) == 3
    assert state.resources.iterations_started == 1
    assert state.recovery.retries_started == 2
    assert state.recovery.model_failures[-1].outcome == "EXHAUSTED"
    assert state.recovery.events[-1].outcome == "ABORT"


def test_exhausted_checker_is_not_a_wrong_draft():
    state, maker, _, _ = run_recovery(
        [GOOD, GOOD], [TransientModelError("temporary")] * 3)
    assert state.stopping.terminal_state == "FAILED"
    assert state.recovery.repairs_started == 0
    assert state.recovery.events[-1].finding.kind == "EVALUATION_UNAVAILABLE"
    assert state.completion.verification.claim_support.status == "INCONCLUSIVE"
    assert len(maker.requests) == 1


def test_repair_allowance_bounds_invalid_proposals():
    state, maker, _, _ = run_recovery([ToolCall("inspect_sync_run", {})] * 6)
    assert state.stopping.terminal_state == "FAILED"
    assert len(maker.requests) == 3
    assert state.recovery.repairs_started == 2
    assert state.recovery.events[-1].outcome == "REPAIR_EXHAUSTED"


def test_budget_denies_repair_before_start():
    state, maker, _, _ = run_recovery([ToolCall("inspect_sync_run", {}), GOOD],
                                     budget=BudgetSpec(1))
    assert state.stopping.budget_reason == "ITERATIONS"
    assert state.recovery.repairs_started == 0
    assert len(maker.requests) == 1


def test_futility_precedes_new_repair_after_completed_evaluation():
    state, maker, _, _ = run_recovery([BAD, GOOD], [CONTRADICTED, SUPPORTED],
                                     futility=FutilitySpec(1))
    assert state.stopping.terminal_state == "FUTILITY"
    assert state.recovery.repairs_started == 0
    assert len(maker.requests) == 1


def test_disabled_failure_policy_preserves_original_behavior():
    state, maker, _, _ = run_recovery([TransientModelError("temporary"), GOOD], policy=None)
    assert state.stopping.terminal_state == "FAILED"
    assert len(maker.requests) == 1
    assert not state.recovery.model_failures


def test_invalid_policy_rejected():
    with pytest.raises(ValueError, match="Failure"):
        LoopContract(SPEC, BudgetSpec(6), failure=2)

# Section 5.5: controlled paired comparison with identical typed faults.

def test_failure_comparison_replays_baseline_and_bounds_recovery():
    import json
    from examples.failure_baseline import compare
    from examples.failure_comparison import run_comparison

    # Check reproducibility against the recorded baseline.
    baseline_path = (Path(__file__).parents[1] /
                     "experiments/failure-handling/baseline-results.json")
    recorded = json.loads(baseline_path.read_text(encoding="utf-8-sig"))
    assert json.loads(json.dumps(compare(), default=str)) == recorded

    result = run_comparison()
    pairs = {p["case_id"]: p for p in result["pairs"]}
    expected = {
        # without: state, iterations, calls, tokens; with: same, retries, repairs
        "temporary_model_failure": (
            ("FAILED", 1, 1, 100), ("SUCCESS", 1, 4, 340, 1, 0)),
        "invalid_tool_arguments": (
            ("FAILED", 1, 1, 100), ("SUCCESS", 3, 5, 440, 0, 1)),
        "prohibited_tool": (
            ("FAILED", 1, 1, 100), ("FAILED", 1, 1, 100, 0, 0)),
        "incorrect_draft": (
            ("SUCCESS", 2, 5, 390), ("SUCCESS", 2, 5, 390, 0, 1)),
        "persistent_model_failure": (
            ("FAILED", 1, 1, 100), ("FAILED", 1, 3, 300, 2, 0)),
        "persistent_invalid_proposal": (
            ("FAILED", 1, 1, 100), ("FAILED", 3, 3, 300, 0, 2)),
        "checker_unavailable": (
            ("FUTILITY", 2, 4, 300), ("FAILED", 1, 4, 250, 2, 0)),
    }
    assert set(pairs) == set(expected)

    def measurements(row):
        resources = row["resources"]
        return (row["stopping"]["terminal_state"],
                resources["iterations_started"],
                resources["model_calls_attempted"],
                resources["total_tokens"])

    for name, (before, after) in expected.items():
        pair = pairs[name]
        assert measurements(pair["without_recovery"]) == before
        recovered = pair["with_recovery"]
        assert measurements(recovered) + (
            recovered["recovery"]["retries_started"],
            recovered["recovery"]["repairs_started"],
        ) == after
        assert pair["additional_model_calls"] == after[2] - before[2]
        assert pair["additional_tokens"] == after[3] - before[3]
        assert pair["recovered_success"] == (
            name in ("temporary_model_failure", "invalid_tool_arguments"))
        assert not pair["lost_success"]
    assert pairs["persistent_model_failure"]["with_recovery"]["recovery"][
        "model_failures"][-1]["outcome"] == "EXHAUSTED"
    assert pairs["persistent_invalid_proposal"]["with_recovery"]["recovery"][
        "events"][-1]["outcome"] == "REPAIR_EXHAUSTED"
    unavailable = pairs["checker_unavailable"]["with_recovery"]
    assert unavailable["recovery"]["events"][-1]["finding"]["kind"] == (
        "EVALUATION_UNAVAILABLE")
    assert unavailable["completion"]["verification"]["claim_support"]["status"] == (
        "INCONCLUSIVE")
    assert unavailable["completion"]["acceptance"] is None
