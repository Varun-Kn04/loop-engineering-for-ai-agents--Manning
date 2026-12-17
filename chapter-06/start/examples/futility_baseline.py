"""Compare investigation scenarios under a fixed budget.

Replay scripted decisions with synthetic resource measurements and optional
futility detection. Offline observation counts are diagnostic only and do not
control execution.

Chapter 5, Section 5.4.
"""
import json
from dataclasses import asdict
from decimal import Decimal

from examples.acceptance_cases import CASES, AcceptanceCase
from examples.defining_done import PARTIAL
from loop_engineering.futility import FutilitySpec
from examples.budget_comparison import MeteredModel, PRICING, SimulatedClock
from examples.defining_done import ROOT
from loop_engineering.budget import BudgetSpec
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.loop_contract import LoopContract
from loop_engineering.loop_controller import run_budgeted_loop
from loop_engineering.types import (
    AcceptanceDecision, ClaimSupportDecision, DraftDecision,
    RequirementJudgment, ToolCall, DraftResponse,
)

BUDGET = BudgetSpec(6, 3000, 60, Decimal("0.01"))


def compare(*, futility: FutilitySpec | None = None, extended: bool = False) -> dict:
    """Replay the investigation scenarios with an optional futility policy."""
    store = DataBridgeStore(ROOT / "data")
    ticket = store.load_ticket("DB-001")
    spec = sync_explanation_spec(ticket)
    inspect = ToolCall("inspect_sync_run", {"run_id": ticket.sync_run_id})
    rejected = ToolCall("inspect_rejected_records", {"run_id": ticket.sync_run_id})
    incomplete, complete = CASES[1], CASES[2]
    incomplete_draft = DraftDecision(incomplete.draft)
    complete_draft = DraftDecision(complete.draft)

    # Use fixed reference labels to script checker judgments.
    def acceptance_for(case):
        return AcceptanceDecision(tuple(
            RequirementJudgment(req.requirement_id, status,
                                "Requirement satisfied" if status == "PASS"
                                else "Required explanation missing")
            for req, status in zip(
                spec.completion_requirements, case.reference_requirements,
                strict=True,
            )
        ))

    cases = (
        ("repeated_inspection", [inspect] * 6, []),
        ("repeated_incomplete_draft", [inspect, rejected] + [incomplete_draft] * 4,
         [incomplete] * 4),
        ("productive_investigation", [inspect, rejected, incomplete_draft, complete_draft],
         [incomplete, complete]),
        ("temporary_stagnation", [inspect, inspect, rejected, incomplete_draft, complete_draft],
         [incomplete, complete]),
    )
    if extended:
        # A second incomplete draft identifies the rejected records but
        # still does not explain the cause. Its profile is R1, R2.
        identified = AcceptanceCase(
            "identified_records",
            DraftResponse(
                "SOURCE_DATA",
                "In run_001, ten records were processed, eight succeeded, "
                "and two were rejected. The outcome was PARTIAL. "
                "Records r009 and r010 were rejected.",
                (PARTIAL,),
            ),
            False, ("PASS", "PASS", "FAIL", "FAIL"),
            "Identifies rejected records but omits the cause.",
        )
        cases += (
            ("oscillating_drafts",
             [incomplete_draft, DraftDecision(identified.draft)] * 3,
             [incomplete, identified] * 3),
            ("delayed_success",
             [inspect, inspect, inspect, rejected, incomplete_draft, complete_draft],
             [incomplete, complete]),
        )
    rows = []
    for name, proposals, draft_cases in cases:
        clock = SimulatedClock()
        maker = MeteredModel(proposals, clock, ModelUsage(60, 40), 2)
        claim = MeteredModel(
            [ClaimSupportDecision("PASS", "Claims agree with trusted evidence")]
            * len(draft_cases), clock, ModelUsage(30, 20), 1,
        )
        acceptance = MeteredModel(
            [acceptance_for(case) for case in draft_cases],
            clock, ModelUsage(50, 40), 3,
        )
        state = run_budgeted_loop(
            LoopContract(spec, BUDGET, futility), ticket, store, maker, claim, acceptance,
            maker_pricing=PRICING, claim_pricing=PRICING,
            acceptance_pricing=PRICING, clock=clock,
        )
        # Offline diagnostic: count exact distinct returned observations.
        # This is not a general measure of novelty, relevance or progress.
        observations = [asdict(obs) for obs in state.observations]
        distinct = {json.dumps(obs, sort_keys=True) for obs in observations}
        rows.append({
            "case_id": name,
            "scripted_proposals": [asdict(proposal) for proposal in proposals],
            "stopping": asdict(state.stopping),
            "resources": asdict(state.resources),
            "model_calls_by_role": {
                "maker": len(maker.requests),
                "claim_support": len(claim.requests),
                "acceptance": len(acceptance.requests),
            },
            "observations": observations,
            "distinct_observations": len(distinct),
            "latest_draft": asdict(state.latest_draft) if state.latest_draft else None,
            "completion": asdict(state.completion) if state.completion else None,
            "complete": state.completion.complete if state.completion else False,
        })
        if futility is not None:
            rows[-1]["progress_history"] = [
                {**asdict(item), "made_progress": item.made_progress}
                for item in state.progress.history
            ]
    return {
        "experiment": "Chapter 5 futility baseline" if futility is None else "Chapter 5 futility enabled",
        "mode": "scripted decisions and synthetic usage, pricing and elapsed time",
        "ticket_id": ticket.ticket_id,
        "budget": asdict(BUDGET),
        "pricing_usd_per_million": asdict(PRICING),
        "cases": rows,
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2, default=str))
