"""Replay support investigations with injected failures.

Use fixed decision sequences, budgets, futility tolerance, and synthetic
resource measurements. An optional recovery policy controls further attempts;
no live model requests are made.

Chapter 5, Section 5.5.
"""
import json

from loop_engineering.failure_policy import FailurePolicy
from dataclasses import asdict

from examples.acceptance_cases import CASES
from examples.budget_comparison import MeteredModel, PRICING, SimulatedClock
from examples.defining_done import ROOT
from examples.futility_baseline import BUDGET
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.futility import FutilitySpec
from loop_engineering.llm.base import ModelError, TransientModelError
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.loop_contract import LoopContract
from loop_engineering.loop_controller import run_budgeted_loop
from loop_engineering.types import (
    AcceptanceDecision, ClaimSupportDecision, DraftDecision,
    RequirementJudgment, ToolCall,
)


class FaultInjectingModel(MeteredModel):
    """Raise an injected model error after recording the attempted request.

    The simulated failed request consumes the same synthetic resources as
    a successful request. These measurements are not provider guarantees.
    """

    def decide(self, request):
        outcome = super().decide(request)
        if isinstance(outcome, ModelError):
            raise outcome
        return outcome


def compare(*, policy: FailurePolicy | None = None,
            typed_faults: bool = False, extended: bool = False) -> dict:
    """Replay failure sequences with an optional recovery policy.

    Use typed faults in both comparison groups to isolate the effect of
    the recovery policy.
    """
    store = DataBridgeStore(ROOT / "data")
    ticket = store.load_ticket("DB-001")
    spec = sync_explanation_spec(ticket)
    inspect = ToolCall("inspect_sync_run", {"run_id": ticket.sync_run_id})
    complete = DraftDecision(CASES[2].draft)
    incorrect = DraftDecision(CASES[4].draft)
    supported = ClaimSupportDecision("PASS", "Claims agree with trusted evidence")
    contradicted = ClaimSupportDecision("FAIL", "Reported counts contradict trusted run")
    accepted = AcceptanceDecision(tuple(
        RequirementJudgment(req.requirement_id, "PASS", "Requirement satisfied")
        for req in spec.completion_requirements
    ))
    fault = TransientModelError if typed_faults else ModelError
    cases = (
        ("temporary_model_failure",
         [fault("Injected temporary model failure"), complete],
         [supported], [accepted]),
        ("invalid_tool_arguments",
         [ToolCall("inspect_sync_run", {}), inspect, complete],
         [supported], [accepted]),
        ("prohibited_tool",
         [ToolCall("rerun_sync", {}), complete],
         [supported], [accepted]),
        ("incorrect_draft",
         [incorrect, complete],
         [contradicted, supported], [accepted]),
        ("persistent_model_failure",
         [fault("Injected persistent model failure") for _ in range(6)],
         [], []),
    )
    if extended:
        cases += (
            ("persistent_invalid_proposal",
             [ToolCall("inspect_sync_run", {}) for _ in range(6)], [], []),
            ("checker_unavailable",
             [complete, complete],
             [fault("Injected claim checker failure") for _ in range(3)]
             + [supported], [accepted]),
        )
    rows = []
    for name, proposals, claims, acceptances in cases:
        clock = SimulatedClock()
        maker = FaultInjectingModel(proposals, clock, ModelUsage(60, 40), 2)
        claim = FaultInjectingModel(claims, clock, ModelUsage(30, 20), 1)
        acceptance = FaultInjectingModel(acceptances, clock, ModelUsage(50, 40), 3)
        state = run_budgeted_loop(
            LoopContract(spec, BUDGET, FutilitySpec(2), policy),
            ticket, store, maker, claim, acceptance,
            maker_pricing=PRICING, claim_pricing=PRICING,
            acceptance_pricing=PRICING, clock=clock,
        )
        # Omit repair checks from this read-only investigation report.
        completion = asdict(state.completion) if state.completion else None
        if completion is not None and completion.get("repair_check") is None:
            completion.pop("repair_check", None)
        row = {

            "case_id": name,
            "scripted_proposals": [
                {"injected_model_error": str(item)} if isinstance(item, ModelError)
                else asdict(item) for item in proposals
            ],
            "stopping": asdict(state.stopping),
            "resources": asdict(state.resources),
            "model_calls_by_role": {
                "maker": len(maker.requests),
                "claim_support": len(claim.requests),
                "acceptance": len(acceptance.requests),
            },
            "observations": [asdict(obs) for obs in state.observations],
            "last_step_error": state.last_result.error if state.last_result else None,
            "latest_draft": asdict(state.latest_draft) if state.latest_draft else None,
            "completion": completion,
            "complete": state.completion.complete if state.completion else False,
            "progress_history": [
                {**asdict(item), "made_progress": item.made_progress}
                for item in state.progress.history
            ],
        }
        if typed_faults or extended or policy is not None:
            def scripted(items):
                return [
                    {"injected_model_error": str(item),
                     "failure_kind": item.finding.kind}
                    if isinstance(item, ModelError) else asdict(item)
                    for item in items
                ]

            row["scripted_proposals"] = scripted(proposals)
            row["scripted_claim_judgments"] = scripted(claims)
            row["scripted_acceptance_judgments"] = scripted(acceptances)
            row["recovery"] = asdict(state.recovery)
        rows.append(row)
    return {
        "experiment": ("Chapter 5 failure-handling baseline" if policy is None
                       else "Chapter 5 recovery enabled"),
        "mode": "injected failures, scripted decisions and synthetic resource measurements",
        "ticket_id": ticket.ticket_id,
        "budget": asdict(BUDGET),
        "max_no_progress_iterations": 2,
        "pricing_usd_per_million": asdict(PRICING),
        "cases": rows,
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2, default=str))
