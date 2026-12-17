"""Compare failure handling with and without recovery.

Keep injected faults, budgets, futility tolerance, and synthetic resource
measurements fixed. Measure successful recovery, additional consumption,
and unsuccessful attempts.

Chapter 5, Section 5.5.
"""
import json
from dataclasses import asdict

from examples.failure_baseline import compare
from loop_engineering.failure_policy import FailurePolicy

POLICY = FailurePolicy(max_retries_per_call=2, max_repairs=2)


def run_comparison() -> dict:
    """Retain paired outcomes and recovery history for every scenario."""
    before = compare(typed_faults=True, extended=True)
    after = compare(policy=POLICY, typed_faults=True, extended=True)
    pairs = []
    for baseline, recovery in zip(before["cases"], after["cases"], strict=True):
        for key in ("case_id", "scripted_proposals", "scripted_claim_judgments",
                    "scripted_acceptance_judgments"):
            if baseline[key] != recovery[key]:
                raise ValueError(f"Comparison differs in {key}")
        pairs.append({
            "case_id": baseline["case_id"],
            "without_recovery": baseline,
            "with_recovery": recovery,
            "additional_model_calls": (
                recovery["resources"]["model_calls_attempted"]
                - baseline["resources"]["model_calls_attempted"]
            ),
            "additional_tokens": (
                recovery["resources"]["total_tokens"]
                - baseline["resources"]["total_tokens"]
            ),
            "recovered_success": recovery["complete"] and not baseline["complete"],
            "lost_success": baseline["complete"] and not recovery["complete"],
        })
    return {
        "experiment": "Chapter 5 failure-handling comparison",
        "mode": before["mode"],
        "ticket_id": before["ticket_id"],
        "budget": before["budget"],
        "max_no_progress_iterations": before["max_no_progress_iterations"],
        "pricing_usd_per_million": before["pricing_usd_per_million"],
        "failure_policy": asdict(POLICY),
        "pairs": pairs,
    }


if __name__ == "__main__":
    print(json.dumps(run_comparison(), indent=2, default=str))
