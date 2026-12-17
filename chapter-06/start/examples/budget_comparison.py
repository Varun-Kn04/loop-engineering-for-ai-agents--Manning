"""Compare the effects of task-wide resource limits.

Replay the same DB-001 decisions with synthetic usage, prices, and elapsed
time. Vary only the budget to isolate its effect on stopping outcomes.

Chapter 5, Section 5.3.
"""
import json
from dataclasses import asdict
from decimal import Decimal

from examples.acceptance_cases import CASES
from examples.defining_done import ROOT
from loop_engineering.budget import BudgetSpec, ModelPricing
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.loop_contract import LoopContract
from loop_engineering.loop_controller import run_budgeted_loop
from loop_engineering.types import (
    AcceptanceDecision, ClaimSupportDecision, DraftDecision,
    RequirementJudgment, ToolCall,
)


class SimulatedClock:
    """Measure simulated execution time without sleeping."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class MeteredModel(ScriptedLanguageModel):
    """Return scripted decisions with fixed synthetic usage per request."""

    def __init__(self, decisions, clock, usage, seconds):
        super().__init__(decisions)
        self.clock = clock
        self.measurement = usage
        self.seconds = seconds
        self.last_measurement = ModelUsage()

    def decide(self, request):
        self.last_measurement = self.measurement
        self.clock.now += self.seconds
        return super().decide(request)

    def reported_usage(self):
        return self.last_measurement


# Illustrative flat rates, not current provider pricing.
PRICING = ModelPricing(Decimal("1"), Decimal("2"))
BUDGETS = (
    ("sufficient_budget", BudgetSpec(5, 1000, 60, Decimal("0.01"))),
    ("iteration_limit", BudgetSpec(3, 1000, 60, Decimal("0.01"))),
    ("token_limit", BudgetSpec(5, 440, 60, Decimal("0.01"))),
    ("time_limit", BudgetSpec(5, 1000, 13, Decimal("0.01"))),
    ("cost_limit", BudgetSpec(5, 1000, 60, Decimal("0.00060"))),
    ("successful_overrun", BudgetSpec(5, 600, 60, Decimal("0.01"))),
)


def compare() -> dict:
    """Vary only resource limits and retain the actual stopping outcomes."""
    store = DataBridgeStore(ROOT / "data")
    ticket = store.load_ticket("DB-001")
    spec = sync_explanation_spec(ticket)
    incomplete = CASES[1]
    complete = CASES[2]
    rows = []
    for name, budget in BUDGETS:
        # Fresh models, state and clock make each run independently repeatable.
        clock = SimulatedClock()
        maker = MeteredModel([
            ToolCall("inspect_sync_run", {"run_id": ticket.sync_run_id}),
            ToolCall("inspect_rejected_records", {"run_id": ticket.sync_run_id}),
            DraftDecision(incomplete.draft),
            DraftDecision(complete.draft),
        ], clock, ModelUsage(60, 40), 2)
        claim = MeteredModel([
            ClaimSupportDecision("PASS", "Claims agree with trusted evidence"),
            ClaimSupportDecision("PASS", "Claims agree with trusted evidence"),
        ], clock, ModelUsage(30, 20), 1)
        judgments = [
            AcceptanceDecision(tuple(
                RequirementJudgment(req.requirement_id, status, finding)
                for req, status, finding in zip(
                    spec.completion_requirements,
                    case.reference_requirements,
                    findings,
                    strict=True,
                )
            ))
            for case, findings in (
                (incomplete, (
                    "Run and outcome identified",
                    "Rejected record IDs missing",
                    "Rejection cause missing",
                    "Causal explanation missing",
                )),
                (complete, (
                    "Run and outcome identified",
                    "Missing records identified and accounted for",
                    "Rejection cause explained using evidence",
                    "Explanation agrees with category",
                )),
            )
        ]
        acceptance = MeteredModel(judgments, clock, ModelUsage(50, 40), 3)
        state = run_budgeted_loop(
            LoopContract(spec, budget), ticket, store, maker, claim, acceptance,
            maker_pricing=PRICING, claim_pricing=PRICING,
            acceptance_pricing=PRICING, clock=clock,
        )
        rows.append({
            "case_id": name,
            "budget": asdict(budget),
            "stopping": asdict(state.stopping),
            "resources": asdict(state.resources),
            "model_calls_by_role": {
                "maker": len(maker.requests),
                "claim_support": len(claim.requests),
                "acceptance": len(acceptance.requests),
            },
            "observations": len(state.observations),
            "latest_draft": asdict(state.latest_draft) if state.latest_draft else None,
            "completion": asdict(state.completion) if state.completion else None,
            "complete": state.completion.complete if state.completion else False,
        })
    return {
        "experiment": "Chapter 5 budget comparison",
        "mode": "scripted decisions and synthetic usage, pricing and elapsed time",
        "ticket_id": ticket.ticket_id,
        "pricing_usd_per_million": asdict(PRICING),
        "cases": rows,
    }


if __name__ == "__main__":
    # Decimal values are serialized as strings to preserve their precision.
    print(json.dumps(compare(), indent=2, default=str))
