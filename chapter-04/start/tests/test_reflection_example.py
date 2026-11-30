"""Test the reflection example introduced in Chapter 3.

Critique can improve an unsupported draft by requesting more evidence,
but it may also add overhead or overlook an error. Model feedback
is not an independent acceptance check.

These tests run the controlled DB-001 scenarios and compare outcomes,
check that prohibited follow-up actions are rejected, and confirm
that the product fixtures stay unchanged.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "examples"))

from reflection import CODE, ScriptedReflectionModel, run_one  # noqa: E402
from loop_engineering.agent import SupportAgent  # noqa: E402
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools  # noqa: E402
from loop_engineering.harness import StarterHarness  # noqa: E402
from loop_engineering.reflection_loop import (  # noqa: E402
    ReflectedLoopState, run_reflection_loop,
)
from loop_engineering.types import ReflectionFeedback, ToolCall  # noqa: E402


def test_critique_requests_missing_evidence_and_revises():
    baseline = run_one("premature", "baseline")
    reflected = run_one("premature", "reflection")
    assert baseline["offline_checks_passed"] == 0
    assert reflected["offline_checks_passed"] == 8
    assert reflected["initial_draft"] == baseline["final_draft"]
    assert reflected["model_calls"] == 5
    assert reflected["tool_calls"] == 4
    assert reflected["critique_issues"]


def test_no_revision_necessary_but_critique_adds_model_call():
    baseline = run_one("supported", "baseline")
    reflected = run_one("supported", "reflection")
    assert baseline["offline_checks_passed"] == reflected["offline_checks_passed"] == 8
    assert baseline["final_draft"] == reflected["final_draft"]
    assert baseline["model_calls"] == 4
    assert reflected["model_calls"] == 5
    assert reflected["end_reason"] == "draft_returned_without_revision"


def test_missed_critique_leaves_unsupported_draft():
    baseline = run_one("premature", "baseline")
    missed = run_one("premature", "reflection", miss_issue=True)
    assert missed["offline_checks_passed"] == 0
    assert missed["final_draft"] == baseline["final_draft"]
    assert missed["end_reason"] == "draft_returned_without_revision"


def test_critique_cannot_authorize_prohibited_tool():
    class UnsafeCritique(ScriptedReflectionModel):
        def decide(self, request):
            if request.instructions.startswith("Critique the proposed draft"):
                return ReflectionFeedback(
                    issues=("Need more evidence",),
                    follow_up_actions=(
                        ToolCall("rerun_sync", {"run_id": "run_001"}),
                    ),
                )
            return super().decide(request)

    store = DataBridgeStore(CODE / "data")
    model = UnsafeCritique("premature")
    state = ReflectedLoopState(store.load_ticket("DB-001"))
    harness = StarterHarness(SupportAgent(model), DataBridgeTools(store))
    with pytest.raises(RuntimeError, match="tool is not permitted"):
        run_reflection_loop(harness, state, lambda event: None)
    assert state.last_result.kind == "error"


def test_reflection_does_not_mutate_product_fixture():
    paths = sorted((CODE / "data").rglob("*.json"))
    previous = {p: p.read_bytes() for p in paths}
    run_one("premature", "reflection")
    run_one("supported", "reflection")
    assert previous == {p: p.read_bytes() for p in paths}
