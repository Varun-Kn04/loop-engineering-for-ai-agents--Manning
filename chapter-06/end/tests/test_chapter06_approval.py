"""Exercise approval boundaries and repair completion without provider calls.

Chapter 6, Section 6.2. Scripted judgments test control flow, not model accuracy.
"""
from dataclasses import replace
from pathlib import Path
import shutil
import json

import pytest

from loop_engineering.approval import ApprovalPolicy, ApprovalResponse, REPAIR_ACTION
from loop_engineering.budget import BudgetSpec
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.loop_contract import LoopContract
from loop_engineering.loop_controller import run_budgeted_loop
from loop_engineering.task_spec import TaskSpec, CompletionRequirement
from loop_engineering.types import (
    AcceptanceDecision, ClaimSupportDecision, DraftDecision, DraftResponse,
    RequirementJudgment, ToolCall,
)

ROOT = Path(__file__).resolve().parents[1] / "data" / "scenarios" / "approval"
REPAIR = ToolCall(REPAIR_ACTION, {"run_id": "run_002", "source_field": "signup_date"})
DRAFT = DraftDecision(DraftResponse(
    "MAPPING_CONFIGURATION",
    "The missing signup_date mapping was corrected and both rejected records synchronized.",
    ("field-mapping-rules#required-mapping",),
))


def run(store, proposals, human=None, *, enabled=True, budget=None, **kwargs):
    ticket = store.load_ticket("DB-002")
    spec = TaskSpec(ticket.customer_request, (
        CompletionRequirement("R1", "Explain the correction and synchronization outcome"),
    ))
    # Let both checkers pass so we can isolate the effect of the approval gate.
    claim = ScriptedLanguageModel([ClaimSupportDecision("PASS", "Supported")])
    acceptance = ScriptedLanguageModel([AcceptanceDecision((
        RequirementJudgment("R1", "PASS", "Satisfied"),
    ))])
    state = run_budgeted_loop(
        LoopContract(spec, budget or BudgetSpec(len(proposals)),
                     approval=ApprovalPolicy(enabled)),
        ticket, store, ScriptedLanguageModel(proposals), claim, acceptance,
        human_approval=human, **kwargs,
    )
    return state, claim, acceptance


@pytest.mark.parametrize("decision", ["APPROVED", "REJECTED", "UNAVAILABLE", None, "MISMATCH"])
def test_human_decision_controls_execution(decision):
    store = DataBridgeStore(ROOT)

    # Keep the proposed repair the same and vary only the human response.
    def human(request):
        if decision is None:
            return None
        # Even a positive response must refer to the action we actually requested.
        if decision == "MISMATCH":
            return ApprovalResponse(replace(request, source_field="other"), "APPROVED")
        return ApprovalResponse(request, decision)

    state, claim, acceptance = run(store, [REPAIR, DRAFT], human)
    assert len(state.approval_requests) == 1
    assert len(state.approval_responses) == (0 if decision is None else 1)
    if decision == "APPROVED":
        assert state.stopping.terminal_state == "SUCCESS"
        assert state.completion.complete
        assert state.completion.repair_check.status == "PASS"
        # Both checkers need evidence of what happened after the repair.
        assert "post_repair_state" in claim.requests[0].input_text
        assert "post_repair_state" in acceptance.requests[0].input_text
        assert state.observations[0].data["outcome"] == "SUCCESS"
    else:
        assert state.stopping.terminal_state == "FAILED"
        assert not state.observations
        assert not claim.requests and not acceptance.requests
    # Historical evidence must survive even an approved repair.
    assert store.load_run("run_002")["outcome"] == "FAILED"


@pytest.mark.parametrize("proposal,enabled", [
    (REPAIR, False),
    (ToolCall(REPAIR_ACTION, {"run_id": "other", "source_field": "signup_date"}), True),
    (ToolCall(REPAIR_ACTION, {"run_id": "run_002", "source_field": "other"}), True),
    (ToolCall("delete_records", {}), True),
])
def test_invalid_or_prohibited_action_never_reaches_reviewer(proposal, enabled):
    # We should never ask a human to authorize an invalid or prohibited action.
    def human(request):
        pytest.fail("Invalid action must not reach the reviewer")

    state, _, _ = run(DataBridgeStore(ROOT), [proposal], human, enabled=enabled)
    assert state.stopping.terminal_state == "FAILED"
    assert not state.approval_requests
    assert not state.observations


def test_read_only_step_does_not_request_approval():
    # Routine investigation should still work without interrupting a human.
    state, _, _ = run(DataBridgeStore(ROOT), [
        ToolCall("inspect_sync_run", {"run_id": "run_002"}),
    ])
    assert len(state.observations) == 1
    assert not state.approval_requests


def test_draft_cannot_substitute_for_repair():
    # A convincing reply is not evidence that the requested change happened.
    state, claim, acceptance = run(DataBridgeStore(ROOT), [DRAFT])
    assert state.stopping.terminal_state != "SUCCESS"
    assert state.completion.repair_check.status == "FAIL"
    assert not claim.requests and not acceptance.requests


def test_approved_repair_can_fail(tmp_path):
    # Change a temporary fixture so the original run records stay intact.
    shutil.copytree(ROOT, tmp_path / "approval")
    root = tmp_path / "approval"
    path = root / "product" / "run_002.json"
    data = json.loads(path.read_text())
    # Introduce a bad date: fixing the mapping alone cannot fix this record.
    data["records"][0]["fields"]["signup_date"] = "invalid"
    path.write_text(json.dumps(data))
    state, claim, acceptance = run(
        DataBridgeStore(root), [REPAIR, DRAFT],
        lambda request: ApprovalResponse(request, "APPROVED"),
    )
    assert state.observations[0].data["outcome"] == "PARTIAL"
    assert state.stopping.terminal_state != "SUCCESS"
    assert state.completion.repair_check.status == "FAIL"
    assert not claim.requests and not acceptance.requests


def test_time_budget_rechecked_after_human_response():
    # Advance a controlled clock instead of making the test wait in real time.
    now = [0.0]

    def human(request):
        # Approval arrives after the budget expires, so execution must not proceed.
        now[0] = 3.0
        return ApprovalResponse(request, "APPROVED")

    state, _, _ = run(
        DataBridgeStore(ROOT), [REPAIR], human,
        budget=BudgetSpec(1, max_seconds=2), clock=lambda: now[0],
    )
    assert state.stopping.terminal_state == "BUDGET_EXHAUSTED"
    assert state.stopping.budget_reason == "TIME"
    assert len(state.approval_responses) == 1
    assert not state.observations
