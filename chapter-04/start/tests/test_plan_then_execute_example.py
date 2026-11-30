"""Test plan-then-execute behavior introduced in Chapter 3.

A plan can avoid repeated model decisions when the required actions
are predictable, but its actions must still pass harness checks.

These tests compare planning with reason-act on DB-003 and check
model-call counts, evidence and drafts, rejected actions and drafts,
failure events, and unchanged fixture data.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "examples"))
from plan_then_execute import DATA_ROOT, SharedTestModel, run_one  # noqa: E402
from loop_engineering.agent import SupportAgent  # noqa: E402
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools  # noqa: E402
from loop_engineering.harness import StarterHarness  # noqa: E402
from loop_engineering.plan_then_execute import (  # noqa: E402
    PlannedLoopState, run_plan_then_execute,
)
from loop_engineering.types import (  # noqa: E402
    DraftDecision, DraftResponse, PlanDecision, ToolCall,
)


def test_comparison_has_identical_evidence_and_draft():
    reason = run_one("reason_act")
    planned = run_one("plan_then_execute")
    assert reason["draft"] == planned["draft"]
    assert reason["step_observations"] == planned["step_observations"]
    assert reason["operations"] == planned["operations"]
    assert all(reason["offline_checks"].values())
    assert all(planned["offline_checks"].values())


def test_planning_makes_two_model_calls_not_four():
    reason = run_one("reason_act")
    planned = run_one("plan_then_execute")
    assert reason["model_calls"] == 4
    assert planned["model_calls"] == 2
    assert reason["tool_calls"] == planned["tool_calls"] == 3
    assert reason["steps"] == planned["steps"] == 4
    assert len(planned["plan"]) == 3
    assert planned["context_characters"] < reason["context_characters"]


def test_plan_runs_under_existing_harness_permissions():
    class ForbiddenPlanModel(SharedTestModel):
        def decide(self, request):
            if request.instructions.startswith("Propose an ordered read-only"):
                return PlanDecision((
                    ToolCall("rerun_sync", {"run_id": "run_003"}),
                ))
            return super().decide(request)

    store = DataBridgeStore(DATA_ROOT)
    harness = StarterHarness(
        SupportAgent(ForbiddenPlanModel()), DataBridgeTools(store)
    )
    state = PlannedLoopState(store.load_ticket("DB-003"))
    events = []
    with pytest.raises(RuntimeError, match="tool is not permitted"):
        run_plan_then_execute(harness, state, events.append)
    assert state.last_result.kind == "error"
    assert state.observations == []
    assert state.next_action_index == 0
    assert events[-2]["event"] == "step_finished"
    assert events[-1]["event"] == "loop_raised"
    assert events[-1]["reason"] == "step_error"
    assert "tool is not permitted" in events[-1]["error"]


def test_invalid_final_draft_records_loop_failure():
    class InvalidDraftModel(SharedTestModel):
        def decide(self, request):
            if request.instructions.startswith("Draft a support reply"):
                return DraftDecision(
                    DraftResponse(category="INVALID", customer_reply="Unsupported")
                )
            return super().decide(request)

    store = DataBridgeStore(DATA_ROOT)
    state = PlannedLoopState(store.load_ticket("DB-003"))
    harness = StarterHarness(
        SupportAgent(InvalidDraftModel()), DataBridgeTools(store)
    )
    events = []
    with pytest.raises(RuntimeError, match="invalid category"):
        run_plan_then_execute(harness, state, events.append)

    assert state.next_action_index == 3
    assert state.iteration == 4
    assert state.last_result.kind == "error"
    assert events[-2]["event"] == "step_finished"
    assert events[-1]["event"] == "loop_raised"
    assert events[-1]["reason"] == "step_error"
    assert "invalid category" in events[-1]["error"]


def test_comparison_does_not_change_fixture_data():
    paths = sorted(p for p in DATA_ROOT.rglob("*") if p.is_file())
    before = {p: p.read_bytes() for p in paths}
    run_one("reason_act")
    run_one("plan_then_execute")
    assert before == {p: p.read_bytes() for p in paths}
