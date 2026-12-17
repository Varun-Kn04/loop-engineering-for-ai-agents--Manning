"""Compare clarification and specialist handoff under controlled conditions.

Chapter 6, Section 6.3. Run with python -m examples.escalation_comparison.
"""
from pathlib import Path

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


def compare(name, scenario, proposals, policy, *, answer=None,
            transfer=None, claim_status="PASS"):
    store = DataBridgeStore(DATA / "scenarios" / scenario)
    ticket = store.load_ticket("DB-004" if scenario == "handoff" else "DB-002")
    spec = TaskSpec(ticket.customer_request, (
        CompletionRequirement("R1", "Explain the failure and satisfy the requested outcome"),
    ))
    maker = ScriptedLanguageModel(proposals)
    # Script the judgments to isolate execution control from model accuracy.
    claim = ScriptedLanguageModel([ClaimSupportDecision(claim_status, "Scripted finding")])
    acceptance = ScriptedLanguageModel([AcceptanceDecision((
        RequirementJudgment("R1", "PASS", "Scripted finding"),
    ))])

    def clarify(request):
        return ClarificationResponse(request, answer) if answer is not None else None

    def handoff(request):
        return HandoffResponse(request, transfer) if transfer is not None else None

    state = run_budgeted_loop(
        LoopContract(spec, BudgetSpec(3), escalation=policy),
        ticket, store, maker, claim, acceptance,
        human_clarification=clarify, human_handoff=handoff,
    )
    print(f"\n{name}")
    print(f"  Terminal state: {state.stopping.terminal_state}")
    print(f"  Reason: {state.stopping.reason}")
    print(f"  Iterations: {state.resources.iterations_started}")
    print(f"  Clarification requests: {len(state.clarification_requests)}")
    print(f"  Handoff requests: {len(state.handoff_requests)}")
    for observation in state.observations:
        if observation.source == "human_clarification":
            print(f"  Validated answer: {observation.data['selected_field']}")
    for response in state.handoff_responses:
        print(f"  Handoff decision: {response.decision}")
    print(f"  Completion verified: {bool(state.completion and state.completion.complete)}")
    print(f"  Model calls (maker/claim/acceptance): "
          f"{len(maker.requests)}/{len(claim.requests)}/{len(acceptance.requests)}")


def main():
    inspect = ToolCall("inspect_rejected_records", {"run_id": "run_002"})
    draft = DraftDecision(DraftResponse(
        "MAPPING_CONFIGURATION",
        "The required signup_date mapping is missing. Map account_created_date to signup_date.",
        ("field-mapping-rules#required-mapping",),
    ))
    proposals = [inspect, ClarificationDecision(), draft]
    clarification = EscalationPolicy(allow_clarification=True, require_clarification=True)
    compare("Clarification supplied", "clarification", proposals, clarification,
            answer="account_created_date")
    compare("Clarification unavailable", "clarification", proposals, clarification)
    compare("Recommendation contradicts clarification", "clarification", proposals,
            clarification, answer="subscription_start_date", claim_status="FAIL")

    # Keep the evidence gap constant and vary only the transfer decision.
    missing = ToolCall("inspect_sync_run", {"run_id": "run_004"})
    policy = EscalationPolicy(allow_handoff=True)
    compare("Handoff accepted", "handoff", [missing], policy, transfer="ACCEPTED")
    compare("Handoff rejected", "handoff", [missing], policy, transfer="REJECTED")

    # Enabling human assistance should not interrupt a routine investigation.
    ordinary = DraftDecision(DraftResponse(
        "MAPPING_CONFIGURATION", "The required signup_date mapping is missing.",
        ("field-mapping-rules#required-mapping",),
    ))
    compare("Independent completion", "mapping", [inspect, ordinary],
            EscalationPolicy(allow_clarification=True, allow_handoff=True))


if __name__ == "__main__":
    main()
