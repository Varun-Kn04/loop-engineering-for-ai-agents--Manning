"""Exercise human assistance boundaries without live provider calls.

Chapter 6, Section 6.3. Scripted judgments test control flow, not accuracy.
"""
from dataclasses import replace
from pathlib import Path

import pytest

from loop_engineering.budget import BudgetSpec
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.escalation import (
    EscalationPolicy, ClarificationResponse, HandoffResponse,
)
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.loop_contract import LoopContract
from loop_engineering.loop_controller import run_budgeted_loop
from loop_engineering.task_spec import TaskSpec, CompletionRequirement
from loop_engineering.types import (
    AcceptanceDecision, ClaimSupportDecision, ClarificationDecision,
    DraftDecision, DraftResponse, RequirementJudgment, ToolCall,
)

DATA = Path(__file__).resolve().parents[1] / "data"
CLARIFY = EscalationPolicy(allow_clarification=True, require_clarification=True)
HANDOFF = EscalationPolicy(allow_handoff=True)
INSPECT = ToolCall("inspect_rejected_records", {"run_id": "run_002"})
MISSING = ToolCall("inspect_sync_run", {"run_id": "run_004"})
DRAFT = DraftDecision(DraftResponse(
    "MAPPING_CONFIGURATION",
    "The required signup_date mapping is missing. Map account_created_date to signup_date.",
    ("field-mapping-rules#required-mapping",),
))


def run(scenario, proposals, policy, *, claim_status="PASS",
        acceptance_status="PASS", budget=None, **kwargs):
    root = DATA / "scenarios" / scenario
    ticket = DataBridgeStore(root).load_ticket(
        "DB-004" if scenario == "handoff" else "DB-002"
    )
    spec = TaskSpec(ticket.customer_request, (
        CompletionRequirement("R1", "Explain the failure and satisfy the requested outcome"),
    ))
    maker = ScriptedLanguageModel(proposals)
    claim = ScriptedLanguageModel([ClaimSupportDecision(claim_status, "Scripted finding")])
    acceptance = ScriptedLanguageModel([AcceptanceDecision((
        RequirementJudgment("R1", acceptance_status, "Scripted finding"),
    ))])
    state = run_budgeted_loop(
        LoopContract(spec, budget or BudgetSpec(len(proposals)), escalation=policy),
        ticket, DataBridgeStore(root), maker, claim, acceptance, **kwargs,
    )
    return state, maker, claim, acceptance


@pytest.mark.parametrize("answer", ["account_created_date", "invalid", None, "MISMATCH"])
def test_clarification_response_controls_continuation(answer):
    def human(request):
        if answer is None:
            return None
        if answer == "MISMATCH":
            return ClarificationResponse(replace(request, ticket_id="other"), "account_created_date")
        return ClarificationResponse(request, answer)

    state, maker, claim, acceptance = run(
        "clarification", [INSPECT, ClarificationDecision(), DRAFT], CLARIFY,
        human_clarification=human,
    )
    assert len(state.clarification_requests) == 1
    if answer == "account_created_date":
        assert state.stopping.terminal_state == "SUCCESS"
        # Both the maker and independent checkers need the validated answer.
        for model in (maker, claim, acceptance):
            assert "human_clarification" in model.requests[-1].input_text
        assert state.observations[-1].data["selected_field"] == answer
        assert state.completion.complete
    else:
        assert state.stopping.terminal_state == "FAILED"
        assert not claim.requests and not acceptance.requests
        assert all(o.source != "human_clarification" for o in state.observations)


@pytest.mark.parametrize("proposals,policy", [
    ([ClarificationDecision()], CLARIFY),
    ([INSPECT, ClarificationDecision()], EscalationPolicy()),
    ([DRAFT], CLARIFY),
])
def test_clarification_requires_permission_and_evidence(proposals, policy):
    def human(request):
        pytest.fail("Unsupported clarification must not reach a human")

    state, _, claim, acceptance = run(
        "clarification", proposals, policy, human_clarification=human,
    )
    assert state.stopping.terminal_state == "FAILED"
    assert not state.clarification_requests
    assert not claim.requests and not acceptance.requests


def test_repeated_clarification_is_not_requested():
    state, _, _, _ = run(
        "clarification", [INSPECT, ClarificationDecision(), ClarificationDecision()],
        CLARIFY, human_clarification=lambda r: ClarificationResponse(r, "account_created_date"),
    )
    assert len(state.clarification_requests) == 1
    assert state.stopping.terminal_state == "FAILED"


def test_checker_can_reject_recommendation_inconsistent_with_answer():
    # The scripted checker rejects the draft; this does not measure live judgment accuracy.
    state, _, claim, acceptance = run(
        "clarification", [INSPECT, ClarificationDecision(), DRAFT], CLARIFY,
        human_clarification=lambda r: ClarificationResponse(r, "subscription_start_date"),
        claim_status="FAIL",
    )
    assert state.stopping.terminal_state != "SUCCESS"
    assert claim.requests and not acceptance.requests


def test_optional_clarification_does_not_force_intervention():
    draft = DraftDecision(DraftResponse(
        "MAPPING_CONFIGURATION", "The required signup_date mapping is missing.",
        ("field-mapping-rules#required-mapping",),
    ))
    state, _, _, _ = run(
        "mapping", [draft], EscalationPolicy(allow_clarification=True, allow_handoff=True),
    )
    assert state.stopping.terminal_state == "SUCCESS"
    assert not state.clarification_requests and not state.handoff_requests


@pytest.mark.parametrize("decision", ["ACCEPTED", "REJECTED", "UNAVAILABLE", None, "MISMATCH"])
def test_handoff_requires_confirmed_acceptance(decision):
    def human(request):
        if decision is None:
            return None
        if decision == "MISMATCH":
            return HandoffResponse(replace(request, reason="other"), "ACCEPTED")
        return HandoffResponse(request, decision)

    state, _, claim, acceptance = run(
        "handoff", [MISSING], HANDOFF, human_handoff=human,
    )
    assert len(state.handoff_requests) == 1
    assert state.handoff_requests[0].failed_action == MISSING
    assert state.handoff_requests[0].unresolved_questions
    assert state.stopping.terminal_state == ("ESCALATED" if decision == "ACCEPTED" else "FAILED")
    # A handoff never establishes completion of the customer's original task.
    assert state.completion is None
    assert not claim.requests and not acceptance.requests


@pytest.mark.parametrize("proposal,policy", [
    (MISSING, EscalationPolicy()),
    (ToolCall("inspect_sync_run", {"run_id": "other"}), HANDOFF),
    (ToolCall("delete_records", {}), HANDOFF),
])
def test_handoff_does_not_bypass_policy(proposal, policy):
    def human(request):
        pytest.fail("This failure must not trigger a handoff")

    state, _, _, _ = run("handoff", [proposal], policy, human_handoff=human)
    assert state.stopping.terminal_state == "FAILED"
    assert not state.handoff_requests


def test_clarification_consumes_elapsed_budget():
    now = [0.0]

    def human(request):
        now[0] = 3.0
        return ClarificationResponse(request, "account_created_date")

    state, _, _, _ = run(
        "clarification", [INSPECT, ClarificationDecision(), DRAFT], CLARIFY,
        human_clarification=human, budget=BudgetSpec(3, max_seconds=2),
        clock=lambda: now[0],
    )
    assert state.stopping.terminal_state == "BUDGET_EXHAUSTED"
    assert state.stopping.budget_reason == "TIME"
    assert len(state.clarification_responses) == 1
    assert all(o.source != "human_clarification" for o in state.observations)


@pytest.mark.parametrize("decision", ["ACCEPTED", "REJECTED"])
def test_handoff_overrun_preserves_actual_transfer(decision):
    now = [0.0]

    def human(request):
        now[0] = 3.0
        return HandoffResponse(request, decision)

    state, _, _, _ = run(
        "handoff", [MISSING], HANDOFF, human_handoff=human,
        budget=BudgetSpec(1, max_seconds=2), clock=lambda: now[0],
    )
    assert state.stopping.terminal_state == (
        "ESCALATED" if decision == "ACCEPTED" else "BUDGET_EXHAUSTED"
    )
    assert "TIME" in state.stopping.budget_overruns


def test_required_clarification_must_be_permitted():
    with pytest.raises(ValueError):
        EscalationPolicy(require_clarification=True)
