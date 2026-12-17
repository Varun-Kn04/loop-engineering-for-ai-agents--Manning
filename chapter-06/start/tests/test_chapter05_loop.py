"""Test contract-governed loop execution.

Use scripted decisions, synthetic usage, and a controlled clock to check
completion, budget limits, futility, and stopping precedence without API calls.

Chapter 5, Sections 5.3 through 5.5.
"""
from decimal import Decimal

import pytest

from examples.defining_done import ROOT, DATE, PARTIAL
from loop_engineering.budget import BudgetSpec, ModelPricing
from loop_engineering.futility import FutilitySpec
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.loop_contract import LoopContract
from loop_engineering.loop_controller import run_budgeted_loop
from loop_engineering.types import (
    AcceptanceDecision, ClaimSupportDecision, DraftDecision, DraftResponse,
    RequirementJudgment, ToolCall,
)

STORE = DataBridgeStore(ROOT / "data")
TICKET = STORE.load_ticket("DB-001")
SPEC = sync_explanation_spec(TICKET)
DRAFT = DraftDecision(DraftResponse(
    "SOURCE_DATA",
    "In run_001, ten records were processed, eight succeeded, and two failed, "
    "resulting in a PARTIAL outcome. Records r009 and r010 were rejected "
    "because their signup_date values were invalid. This field requires a "
    "valid calendar date in YYYY-MM-DD format.",
    (PARTIAL, DATE),
))
INCOMPLETE = DraftDecision(DraftResponse(
    "SOURCE_DATA", "Records with invalid signup_date values are rejected.", (DATE,)
))
CLAIM = ClaimSupportDecision("PASS", "Supported")
PASS = AcceptanceDecision(tuple(
    RequirementJudgment(r.requirement_id, "PASS", "Satisfied")
    for r in SPEC.completion_requirements
))
FAIL = AcceptanceDecision(tuple(
    RequirementJudgment(r.requirement_id, "FAIL", "Missing explanation")
    for r in SPEC.completion_requirements
))


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


class MeteredModel(ScriptedLanguageModel):
    """Simulate one measured request without provider dependencies."""

    def __init__(self, decisions, *, usage=ModelUsage(6, 4), clock=None, seconds=0):
        super().__init__(decisions)
        self.measurement = usage
        self.clock = clock
        self.seconds = seconds

    def decide(self, request):
        if self.clock is not None:
            self.clock.now += self.seconds
        return super().decide(request)

    def reported_usage(self):
        return self.measurement


def run(budget, maker, claim=None, acceptance=None, *, futility=None, **kwargs):
    return run_budgeted_loop(
        LoopContract(SPEC, budget, futility), TICKET, STORE, maker,
        claim if claim is not None else MeteredModel([CLAIM]),
        acceptance if acceptance is not None else MeteredModel([PASS]),
        **kwargs,
    )


def test_success_in_last_permitted_iteration():
    state = run(BudgetSpec(1), MeteredModel([DRAFT]))
    assert state.stopping.terminal_state == "SUCCESS"
    assert state.completion.complete
    assert state.resources.iterations_started == state.iteration == 1
    assert state.resources.model_calls_attempted == 3
    assert state.resources.harness_steps == 1


def test_repeated_tool_actions_stop_at_iteration_budget():
    tool = ToolCall("inspect_sync_run", {"run_id": "run_001"})
    maker = MeteredModel([tool] * 4)
    state = run(BudgetSpec(2), maker)
    assert state.stopping.terminal_state == "BUDGET_EXHAUSTED"
    assert state.stopping.budget_reason == "ITERATIONS"
    assert len(state.observations) == len(maker.requests) == 2
    assert state.resources.model_calls_attempted == 2


def test_token_budget_denies_claim_and_retains_deterministic_checks():
    claim = MeteredModel([CLAIM])
    state = run(BudgetSpec(2, max_tokens=10), MeteredModel([DRAFT]), claim)
    assert state.stopping.budget_reason == "TOKENS"
    assert state.completion.verification.deterministic.all_implemented_checks_pass
    assert state.completion.verification.claim_support is None
    assert state.completion.acceptance is None
    assert not state.completion.complete
    assert not claim.requests


def test_token_budget_denies_acceptance_and_retains_claim_support():
    acceptance = MeteredModel([PASS])
    state = run(BudgetSpec(2, max_tokens=20), MeteredModel([DRAFT]), acceptance=acceptance)
    assert state.stopping.terminal_state == "BUDGET_EXHAUSTED"
    assert state.stopping.budget_reason == "TOKENS"
    assert state.completion.verification.all_checks_pass
    assert state.completion.acceptance is None
    assert not acceptance.requests
    assert state.latest_draft == DRAFT.draft


@pytest.mark.parametrize("limit, overruns", [(30, ()), (25, ("TOKENS",))])
def test_success_at_or_beyond_token_boundary(limit, overruns):
    state = run(BudgetSpec(1, max_tokens=limit), MeteredModel([DRAFT]))
    assert state.stopping.terminal_state == "SUCCESS"
    assert state.stopping.budget_overruns == overruns
    assert state.resources.total_tokens == 30


def test_final_checker_time_overrun_preserves_success():
    clock = Clock()
    acceptance = MeteredModel([PASS], clock=clock, seconds=3)
    state = run(BudgetSpec(1, max_seconds=2), MeteredModel([DRAFT]),
                acceptance=acceptance, clock=clock)
    assert state.stopping.terminal_state == "SUCCESS"
    assert state.stopping.budget_overruns == ("TIME",)


def test_maker_time_overrun_prevents_harness_execution():
    clock = Clock()
    maker = MeteredModel([DRAFT], clock=clock, seconds=3)
    state = run(BudgetSpec(1, max_seconds=2), maker, clock=clock)
    assert state.stopping.budget_reason == "TIME"
    assert state.resources.harness_steps == 0
    assert state.latest_draft is None


def test_cost_limit_applies_across_roles():
    pricing = ModelPricing(Decimal("1"), Decimal("1"))
    state = run(BudgetSpec(2, max_cost_usd=Decimal("0.00002")), MeteredModel([DRAFT]),
                maker_pricing=pricing, claim_pricing=pricing, acceptance_pricing=pricing)
    assert state.stopping.budget_reason == "COST"
    assert state.resources.estimated_cost_usd == Decimal("0.00002")
    assert state.completion.verification.all_checks_pass
    assert state.completion.acceptance is None


def test_unknown_token_usage_prevents_further_model_work():
    state = run(BudgetSpec(2, max_tokens=100), ScriptedLanguageModel([DRAFT]))
    assert state.stopping.budget_reason == "TOKEN_USAGE_UNKNOWN"
    assert not state.resources.tokens_complete
    assert state.resources.model_calls_attempted == 1


def test_incomplete_draft_receives_findings_then_can_complete():
    maker = MeteredModel([INCOMPLETE, DRAFT])
    state = run(BudgetSpec(2), maker, MeteredModel([CLAIM, CLAIM]), MeteredModel([FAIL, PASS]))
    assert state.stopping.terminal_state == "SUCCESS"
    assert state.resources.iterations_started == 2
    assert state.resources.model_calls_attempted == 6
    assert "Missing explanation" in maker.requests[1].input_text
    assert state.latest_draft == DRAFT.draft


def test_incomplete_draft_is_not_success_at_iteration_limit():
    state = run(BudgetSpec(1), MeteredModel([INCOMPLETE]), acceptance=MeteredModel([FAIL]))
    assert state.stopping.budget_reason == "ITERATIONS"
    assert not state.completion.complete
    assert state.completion.acceptance.judgments[0].status == "FAIL"


def test_harness_still_rejects_prohibited_actions():
    state = run(BudgetSpec(2), MeteredModel([ToolCall("rerun_sync", {})]))
    assert state.stopping.terminal_state == "FAILED"
    assert "not permitted" in state.stopping.reason
    assert not state.observations


def test_maker_failure_is_not_budget_exhaustion():
    state = run(BudgetSpec(2), MeteredModel([]))
    assert state.stopping.terminal_state == "FAILED"
    assert state.resources.model_calls_attempted == 1


def test_missing_pricing_rejected_at_binding():
    maker = MeteredModel([DRAFT])
    with pytest.raises(ValueError, match="pricing"):
        run(BudgetSpec(2, max_cost_usd=Decimal("1")), maker)
    assert not maker.requests


def test_mismatched_goal_rejected_before_execution():
    from loop_engineering.task_spec import TaskSpec
    maker = MeteredModel([DRAFT])
    contract = LoopContract(TaskSpec("Different goal", SPEC.completion_requirements), BudgetSpec(2))
    with pytest.raises(ValueError, match="goal"):
        run_budgeted_loop(contract, TICKET, STORE, maker, maker, maker)
    assert not maker.requests

# Section 5.3: controlled comparison of budget limits

def test_budget_comparison_varies_only_resource_limits():
    from examples.budget_comparison import compare

    rows = {row["case_id"]: row for row in compare()["cases"]}
    expected = {
        "sufficient_budget": ("SUCCESS", None, 680, 16, 4, 8, ()),
        "iteration_limit": ("BUDGET_EXHAUSTED", "ITERATIONS", 440, 10, 3, 5, ()),
        "token_limit": ("BUDGET_EXHAUSTED", "TOKENS", 440, 10, 3, 5, ()),
        "time_limit": ("BUDGET_EXHAUSTED", "TIME", 590, 13, 4, 7, ()),
        "cost_limit": ("BUDGET_EXHAUSTED", "COST", 440, 10, 3, 5, ("COST",)),
        "successful_overrun": ("SUCCESS", None, 680, 16, 4, 8, ("TOKENS",)),
    }
    assert set(rows) == set(expected)
    for name, (terminal, denial, tokens, seconds, iterations, calls, overruns) in expected.items():
        row = rows[name]
        assert row["stopping"]["terminal_state"] == terminal
        assert row["stopping"]["budget_reason"] == denial
        assert row["stopping"]["budget_overruns"] == overruns
        assert row["resources"]["total_tokens"] == tokens
        assert row["resources"]["elapsed_seconds"] == seconds
        assert row["resources"]["iterations_started"] == iterations
        assert row["resources"]["model_calls_attempted"] == calls
        assert row["complete"] == (terminal == "SUCCESS")
        assert sum(row["model_calls_by_role"].values()) == calls
    assert rows["time_limit"]["completion"]["verification"]["claim_support"]["status"] == "PASS"
    assert rows["time_limit"]["completion"]["acceptance"] is None
    assert rows["iteration_limit"]["completion"]["acceptance"]["judgments"][2]["status"] == "FAIL"
    assert rows["sufficient_budget"]["latest_draft"] == rows["successful_overrun"]["latest_draft"]

# Section 5.4: budget-only baseline.

def test_futility_baseline_exposes_stagnation_without_preventing_success():
    from examples.futility_baseline import compare

    rows = {row["case_id"]: row for row in compare()["cases"]}
    expected = {
        "repeated_inspection": ("BUDGET_EXHAUSTED", 6, 6, 600, 12, 6, 1),
        "repeated_incomplete_draft": ("BUDGET_EXHAUSTED", 6, 14, 1160, 28, 2, 2),
        "productive_investigation": ("SUCCESS", 4, 8, 680, 16, 2, 2),
        "temporary_stagnation": ("SUCCESS", 5, 9, 780, 18, 3, 2),
    }
    assert set(rows) == set(expected)
    for name, (terminal, iterations, calls, tokens, seconds, observations, distinct) in expected.items():
        row = rows[name]
        usage = row["resources"]
        assert row["stopping"]["terminal_state"] == terminal
        assert row["stopping"]["budget_reason"] == (
            "ITERATIONS" if terminal == "BUDGET_EXHAUSTED" else None
        )
        assert row["stopping"]["budget_overruns"] == ()
        assert usage["iterations_started"] == iterations
        assert usage["model_calls_attempted"] == calls
        assert usage["total_tokens"] == tokens
        assert usage["elapsed_seconds"] == seconds
        assert len(row["observations"]) == observations
        assert row["distinct_observations"] == distinct
        assert row["complete"] == (terminal == "SUCCESS")
    assert rows["repeated_inspection"]["completion"] is None
    incomplete = rows["repeated_incomplete_draft"]["completion"]
    assert incomplete["verification"]["claim_support"]["status"] == "PASS"
    assert [j["status"] for j in incomplete["acceptance"]["judgments"]] == [
        "PASS", "FAIL", "FAIL", "FAIL",
    ]

# Section 5.4: progress-governed continuation and stopping precedence.

INSPECT = ToolCall("inspect_sync_run", {"run_id": "run_001"})
REJECTED = ToolCall("inspect_rejected_records", {"run_id": "run_001"})


def test_futility_stops_repeated_inspections_without_extra_model_call():
    maker = MeteredModel([INSPECT] * 6)
    state = run(BudgetSpec(6), maker, futility=FutilitySpec(2))
    assert state.stopping.terminal_state == "FUTILITY"
    assert state.stopping.budget_reason is None
    assert state.resources.iterations_started == len(maker.requests) == 3
    assert state.progress.consecutive_no_progress == 2
    assert [r.made_progress for r in state.progress.history] == [True, False, False]
    assert len(state.observations) == 3


def test_temporary_stagnation_can_recover():
    state = run(BudgetSpec(6), MeteredModel([INSPECT, INSPECT, REJECTED, DRAFT]),
                futility=FutilitySpec(2))
    assert state.stopping.terminal_state == "SUCCESS"
    assert [r.consecutive_no_progress for r in state.progress.history] == [0, 1, 0, 0]
    assert state.progress.history[-1].evaluation_change == "IMPROVED"


def test_repeated_incomplete_drafts_stop_before_budget():
    maker = MeteredModel([INCOMPLETE] * 6)
    state = run(BudgetSpec(6), maker, MeteredModel([CLAIM] * 6),
                MeteredModel([FAIL] * 6), futility=FutilitySpec(2))
    assert state.stopping.terminal_state == "FUTILITY"
    assert state.resources.iterations_started == 2
    assert state.resources.model_calls_attempted == 6
    assert state.latest_draft == INCOMPLETE.draft
    assert not state.completion.complete


def test_budget_takes_precedence_when_futility_also_reached():
    state = run(BudgetSpec(3), MeteredModel([INSPECT] * 6), futility=FutilitySpec(2))
    assert state.stopping.terminal_state == "BUDGET_EXHAUSTED"
    assert state.stopping.budget_reason == "ITERATIONS"
    assert state.progress.consecutive_no_progress == 2
    assert state.resources.iterations_started == 3


def test_token_denial_precedes_futility():
    state = run(BudgetSpec(6, max_tokens=30), MeteredModel([INSPECT] * 6),
                futility=FutilitySpec(2))
    assert state.stopping.budget_reason == "TOKENS"
    assert state.progress.consecutive_no_progress == 2
    assert state.resources.model_calls_attempted == 3


def test_success_precedes_next_iteration_budget_check():
    state = run(BudgetSpec(1, max_tokens=25), MeteredModel([DRAFT]),
                futility=FutilitySpec(1))
    assert state.stopping.terminal_state == "SUCCESS"
    assert state.stopping.budget_overruns == ("TOKENS",)
    assert len(state.progress.history) == 1


def test_budget_interrupted_evaluation_retains_partial_report_not_progress_sample():
    state = run(BudgetSpec(6, max_tokens=20), MeteredModel([DRAFT]),
                futility=FutilitySpec(1))
    assert state.stopping.terminal_state == "BUDGET_EXHAUSTED"
    assert state.completion.verification.all_checks_pass
    assert state.completion.acceptance is None
    assert not state.progress.history


def test_controlled_execution_failure_is_not_futility():
    state = run(BudgetSpec(6), MeteredModel([INSPECT, ToolCall("rerun_sync", {})]),
                futility=FutilitySpec(1))
    assert state.stopping.terminal_state == "FAILED"
    assert len(state.progress.history) == 1


def test_disabled_futility_preserves_budget_only_execution():
    state = run(BudgetSpec(4), MeteredModel([INSPECT] * 4))
    assert state.stopping.budget_reason == "ITERATIONS"
    assert not state.progress.history


def test_false_futility_is_possible_with_delayed_success():
    sequence = [INSPECT, INSPECT, INSPECT, REJECTED, DRAFT]
    stopped = run(BudgetSpec(6), MeteredModel(sequence), futility=FutilitySpec(2))
    completed = run(BudgetSpec(6), MeteredModel(sequence), futility=FutilitySpec(3))
    assert stopped.stopping.terminal_state == "FUTILITY"
    assert completed.stopping.terminal_state == "SUCCESS"


def test_invalid_futility_policy_rejected_at_contract_construction():
    with pytest.raises(ValueError, match="Futility"):
        LoopContract(SPEC, BudgetSpec(6), 2)

# Section 5.4: paired experiments preserve the budget and decision scripts.

def test_futility_comparison_preserves_productive_runs_and_exposes_tradeoffs():
    from examples.futility_comparison import run_comparison

    result = run_comparison()
    pairs = {row["case_id"]: row for row in result["pairs"]}
    expected = {
        # baseline calls/tokens, enabled iterations/calls/tokens/outcome
        "repeated_inspection": (6, 600, 3, 3, 300, "FUTILITY"),
        "repeated_incomplete_draft": (14, 1160, 5, 11, 920, "FUTILITY"),
        "productive_investigation": (8, 680, 4, 8, 680, "SUCCESS"),
        "temporary_stagnation": (9, 780, 5, 9, 780, "SUCCESS"),
        "oscillating_drafts": (18, 1440, 4, 12, 960, "FUTILITY"),
        "delayed_success": (10, 880, 3, 3, 300, "FUTILITY"),
    }
    assert set(pairs) == set(expected)
    for name, (before_calls, before_tokens, iterations, calls, tokens, terminal) in expected.items():
        pair = pairs[name]
        before, after = pair["budget_only"], pair["futility_enabled"]
        assert before["resources"]["model_calls_attempted"] == before_calls
        assert before["resources"]["total_tokens"] == before_tokens
        assert after["resources"]["iterations_started"] == iterations
        assert after["resources"]["model_calls_attempted"] == calls
        assert after["resources"]["total_tokens"] == tokens
        assert after["stopping"]["terminal_state"] == terminal
        assert pair["model_calls_saved"] == before_calls - calls
        assert pair["tokens_saved"] == before_tokens - tokens
        assert pair["lost_success"] == (name == "delayed_success")
        assert before["scripted_proposals"] == after["scripted_proposals"]
        assert len(after["progress_history"]) == iterations
    oscillation = pairs["oscillating_drafts"]["futility_enabled"]["progress_history"]
    assert [r["evaluation_change"] for r in oscillation] == [
        "IMPROVED", "IMPROVED", "REGRESSED", "UNCHANGED",
    ]
    assert [r["consecutive_no_progress"] for r in oscillation] == [0, 0, 1, 2]
    relaxed = result["delayed_success_tolerance_3"]
    assert relaxed["complete"]
    assert relaxed["resources"]["total_tokens"] == 880
    assert relaxed["resources"]["iterations_started"] == 6

# Section 5.5: failure handling without recovery.

def test_failure_baseline_distinguishes_existing_correction_from_execution_failure():
    from examples.failure_baseline import compare

    rows = {row["case_id"]: row for row in compare()["cases"]}
    expected = {
        # terminal, iterations, model calls, harness steps, synthetic tokens
        "temporary_model_failure": ("FAILED", 1, 1, 0, 100),
        "invalid_tool_arguments": ("FAILED", 1, 1, 1, 100),
        "prohibited_tool": ("FAILED", 1, 1, 1, 100),
        "incorrect_draft": ("SUCCESS", 2, 5, 2, 390),
        "persistent_model_failure": ("FAILED", 1, 1, 0, 100),
    }
    assert set(rows) == set(expected)
    for name, (terminal, iterations, calls, steps, tokens) in expected.items():
        row = rows[name]
        usage = row["resources"]
        assert row["stopping"]["terminal_state"] == terminal
        assert row["stopping"]["budget_reason"] is None
        assert usage["iterations_started"] == iterations
        assert usage["model_calls_attempted"] == calls
        assert usage["harness_steps"] == steps
        assert usage["total_tokens"] == tokens
        assert row["complete"] == (terminal == "SUCCESS")
    assert rows["temporary_model_failure"]["stopping"]["reason"] == (
        rows["persistent_model_failure"]["stopping"]["reason"]
    )
    assert "run_id" in rows["invalid_tool_arguments"]["last_step_error"]
    assert "not permitted" in rows["prohibited_tool"]["last_step_error"]
    assert not rows["prohibited_tool"]["observations"]
    assert rows["incorrect_draft"]["model_calls_by_role"] == {
        "maker": 2, "claim_support": 2, "acceptance": 1,
    }
    assert [r["evaluation_change"]
            for r in rows["incorrect_draft"]["progress_history"]] == [
        "UNAVAILABLE", "IMPROVED",
    ]
