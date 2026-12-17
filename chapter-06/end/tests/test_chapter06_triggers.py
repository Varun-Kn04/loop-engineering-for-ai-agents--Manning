"""Validate the initiation boundary without a scheduler or live model.

Chapter 6, Section 6.4.
"""
from dataclasses import replace
from pathlib import Path

import pytest

from loop_engineering.budget import BudgetSpec
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.escalation import EscalationPolicy, HandoffResponse
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.task_spec import CompletionRequirement
from loop_engineering.triggered_execution import (
    Trigger, ExecutionProfile, execute_trigger,
)
from loop_engineering.types import (
    AcceptanceDecision, ClaimSupportDecision, ClarificationDecision,
    DraftDecision, DraftResponse, RequirementJudgment, ToolCall,
)

DATA = Path(__file__).resolve().parents[1] / "data"
REQUIREMENTS = (CompletionRequirement("R1", "Explain the missing records"),)
PROFILE = ExecutionProfile(
    DataBridgeStore(DATA), "customer_acme", REQUIREMENTS, BudgetSpec(3),
)
PROPOSALS = [
    ToolCall("inspect_sync_run", {"run_id": "run_001"}),
    ToolCall("inspect_rejected_records", {"run_id": "run_001"}),
    DraftDecision(DraftResponse(
        "SOURCE_DATA",
        "Eight records synchronized. Two were rejected because their signup_date values were invalid.",
        ("source-data-requirements#signup-date",),
    )),
]


def models(proposals):
    return (
        ScriptedLanguageModel(proposals),
        ScriptedLanguageModel([ClaimSupportDecision("PASS", "Scripted finding")]),
        ScriptedLanguageModel([AcceptanceDecision((
            RequirementJudgment("R1", "PASS", "Scripted finding"),
        ))]),
    )


def test_trigger_kinds_use_the_same_execution_mechanism():
    # Give every initiation mode fresh models and the same trusted profile.
    runs = [
        execute_trigger(Trigger(kind, "DB-001"), {"DB-001": PROFILE}, *models(PROPOSALS))
        for kind in ("MANUAL", "SCHEDULED", "EVENT")
    ]
    for run in runs:
        assert run.state.stopping.terminal_state == "SUCCESS"
        assert run.state.completion.complete
        assert run.state.resources.iterations_started == 3
        assert run.state.observations == runs[0].state.observations
        assert run.state.latest_draft == runs[0].state.latest_draft
        assert not run.state.clarification_requests and not run.state.handoff_requests
    assert [run.trigger.kind for run in runs] == ["MANUAL", "SCHEDULED", "EVENT"]
    assert len({id(run.state) for run in runs}) == 3


@pytest.mark.parametrize("trigger,profile", [
    (Trigger("UNKNOWN", "DB-001"), PROFILE),
    (Trigger("EVENT", "DB-999"), PROFILE),
    (Trigger("SCHEDULED", "DB-001"), replace(PROFILE, customer_scope="other")),
])
def test_invalid_trigger_is_rejected_before_model_calls(trigger, profile):
    roles = models(PROPOSALS)
    with pytest.raises(ValueError):
        execute_trigger(trigger, {"DB-001": profile}, *roles)
    assert all(not role.requests for role in roles)


def test_trigger_cannot_expand_the_budget():
    profile = replace(PROFILE, budget=BudgetSpec(1))
    run = execute_trigger(Trigger("EVENT", "DB-001"), {"DB-001": profile}, *models(PROPOSALS))
    assert run.state.stopping.terminal_state == "BUDGET_EXHAUSTED"
    assert run.state.resources.iterations_started == 1


def test_unattended_execution_stops_when_required_clarification_is_unavailable():
    profile = replace(
        PROFILE, store=DataBridgeStore(DATA / "scenarios" / "clarification"),
        escalation=EscalationPolicy(allow_clarification=True, require_clarification=True),
    )
    run = execute_trigger(
        Trigger("EVENT", "DB-002"), {"DB-002": profile},
        *models([ToolCall("inspect_rejected_records", {"run_id": "run_002"}),
                 ClarificationDecision()]),
    )
    # Starting automatically does not remove the requirement for human input.
    assert run.state.stopping.terminal_state == "FAILED"
    assert len(run.state.clarification_requests) == 1
    assert not run.state.clarification_responses


def test_scheduled_execution_can_transfer_unresolved_work():
    profile = replace(
        PROFILE, store=DataBridgeStore(DATA / "scenarios" / "handoff"),
        escalation=EscalationPolicy(allow_handoff=True),
    )
    run = execute_trigger(
        Trigger("SCHEDULED", "DB-004"), {"DB-004": profile},
        *models([ToolCall("inspect_sync_run", {"run_id": "run_004"})]),
        human_handoff=lambda request: HandoffResponse(request, "ACCEPTED"),
    )
    assert run.state.stopping.terminal_state == "ESCALATED"
    assert run.state.completion is None
    assert len(run.state.handoff_responses) == 1
