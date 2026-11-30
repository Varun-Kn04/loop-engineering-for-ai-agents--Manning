"""Compare reflection with independent category verification.

Introduced in Chapter 4 (Section 4.2.3), this experiment compares
two approaches to resolving ticket DB-001:

- Reflection without independent verification.
- Reflection followed by category verification and correction.

Both approaches use scripted model decisions to reproduce the
same incorrect diagnosis. The comparison demonstrates the effect
of adding verification, not live-model performance.
"""
from __future__ import annotations

import json
from pathlib import Path

from reflection import ScriptedReflectionModel, offline_checks, run_one
from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.harness import StarterHarness
from loop_engineering.reflection_loop import ReflectedLoopState
from loop_engineering.verified_loop import run_verified_reflection

ROOT = Path(__file__).resolve().parents[1]


def compare() -> dict:
    """Compare verification outcomes and execution effort for DB-001."""
    # Baseline: reflection fails to identify the incorrect diagnosis.
    baseline = run_one("premature", "reflection", miss_issue=True)

    # Repeat the scenario with independent category verification.
    # Use the same scripted model configuration as the baseline.
    store = DataBridgeStore(ROOT / "data")
    ticket = store.load_ticket("DB-001")
    model = ScriptedReflectionModel("premature", miss_issue=True)
    events: list[dict] = []
    state = ReflectedLoopState(ticket)
    outcome = run_verified_reflection(
        StarterHarness(SupportAgent(model), DataBridgeTools(store)),
        state,
        events.append,
    )

    # Evaluate the final draft against the offline reference checks.
    # These checks do not influence execution of the agent loop.
    checks = offline_checks(outcome.draft)

    return {
        "case": "DB-001",
        "setting": "scripted deterministic model, simulated product state",
        "baseline": {
            "category": baseline["final_draft"]["category"],
            "offline_checks_passed": baseline["offline_checks_passed"],
            "model_calls": baseline["model_calls"],
            "harness_steps": baseline["harness_steps"],
            "return_reason": baseline["end_reason"],
        },
        "with_verification": {
            "category": outcome.draft.category,
            "category_check": outcome.verification.status,
            "revised": outcome.revised,
            "offline_checks_passed": sum(checks.values()),
            "model_calls": len(model.requests),
            "harness_steps": state.iteration,
            "verification_statuses": [
                e["status"] for e in events if e["event"] == "verification_finished"
            ],
        },
        "limitations": [
            "Only root-cause category is checked by the runtime verifier.",
            "Offline checks are reference-specific and are not runtime acceptance checks.",
            "No live-provider performance, token, cost, or latency claims.",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2, sort_keys=True))
