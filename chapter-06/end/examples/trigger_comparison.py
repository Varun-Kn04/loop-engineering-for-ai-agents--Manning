"""Compare manual, scheduled, and event-triggered support investigations.

Chapter 6, Section 6.4. Run with python -m examples.trigger_comparison.
"""
from pathlib import Path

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


def compare(name, trigger, profile, proposals, *, human_handoff=None):
    # Fresh scripted models isolate initiation behavior from model variability.
    maker = ScriptedLanguageModel(proposals)
    claim = ScriptedLanguageModel([ClaimSupportDecision("PASS", "Scripted finding")])
    acceptance = ScriptedLanguageModel([AcceptanceDecision((
        RequirementJudgment("R1", "PASS", "Scripted finding"),
    ))])
    run = execute_trigger(
        trigger, {trigger.ticket_id: profile}, maker, claim, acceptance,
        human_handoff=human_handoff,
    )
    state = run.state
    print(f"\n{name}")
    print(f"  Trigger: {run.trigger.kind}")
    print(f"  Ticket: {run.trigger.ticket_id}")
    print(f"  Terminal state: {state.stopping.terminal_state}")
    print(f"  Reason: {state.stopping.reason}")
    print(f"  Iterations: {state.resources.iterations_started}")
    print(f"  Clarification requests: {len(state.clarification_requests)}")
    print(f"  Handoff requests: {len(state.handoff_requests)}")
    print(f"  Completion verified: {bool(state.completion and state.completion.complete)}")
    print(f"  Model calls (maker/claim/acceptance): "
          f"{len(maker.requests)}/{len(claim.requests)}/{len(acceptance.requests)}")
    return run


def main():
    ordinary = ExecutionProfile(
        DataBridgeStore(DATA), "customer_acme",
        (CompletionRequirement("R1", "Explain the missing records"),),
        BudgetSpec(3),
    )
    proposals = [
        ToolCall("inspect_sync_run", {"run_id": "run_001"}),
        ToolCall("inspect_rejected_records", {"run_id": "run_001"}),
        DraftDecision(DraftResponse(
            "SOURCE_DATA",
            "Eight records synchronized. Two were rejected because their signup_date values were invalid.",
            ("source-data-requirements#signup-date",),
        )),
    ]
    # Change only the initiation mechanism for the same investigation.
    for kind in ("MANUAL", "SCHEDULED", "EVENT"):
        compare(f"{kind} routine investigation", Trigger(kind, "DB-001"),
                ordinary, proposals)

    clarification = ExecutionProfile(
        DataBridgeStore(DATA / "scenarios" / "clarification"), "customer_acme",
        (CompletionRequirement("R1", "Explain the failure and recommend the intended mapping"),),
        BudgetSpec(3),
        EscalationPolicy(allow_clarification=True, require_clarification=True),
    )
    # No clarification callback is available during this unattended run.
    compare("Event-triggered investigation requiring clarification",
            Trigger("EVENT", "DB-002"), clarification,
            [ToolCall("inspect_rejected_records", {"run_id": "run_002"}),
             ClarificationDecision()])

    handoff = ExecutionProfile(
        DataBridgeStore(DATA / "scenarios" / "handoff"), "customer_acme",
        (CompletionRequirement("R1", "Explain the synchronization failure"),),
        BudgetSpec(3), EscalationPolicy(allow_handoff=True),
    )
    compare("Scheduled investigation requiring specialist assistance",
            Trigger("SCHEDULED", "DB-004"), handoff,
            [ToolCall("inspect_sync_run", {"run_id": "run_004"})],
            human_handoff=lambda request: HandoffResponse(request, "ACCEPTED"))


if __name__ == "__main__":
    main()
