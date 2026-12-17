"""Compare budget-only and futility-aware execution.

Replay identical decisions with the same budget and synthetic measurements.
Compare thresholds of two and three to examine resource savings and the
risk of premature termination.

Chapter 5, Section 5.4.
"""
import json

from examples.futility_baseline import compare
from loop_engineering.futility import FutilitySpec


def run_comparison() -> dict:
    baseline = compare(extended=True)
    enabled = compare(futility=FutilitySpec(2), extended=True)
    delayed = next(row for row in compare(
        futility=FutilitySpec(3), extended=True
    )["cases"] if row["case_id"] == "delayed_success")

    pairs = []
    for before, after in zip(baseline["cases"], enabled["cases"], strict=True):
        if (before["case_id"] != after["case_id"]
                or before["scripted_proposals"] != after["scripted_proposals"]):
            raise ValueError("Comparison scripts differ")
        pairs.append({
            "case_id": before["case_id"],
            "budget_only": before,
            "futility_enabled": after,
            "model_calls_saved": (
                before["resources"]["model_calls_attempted"]
                - after["resources"]["model_calls_attempted"]
            ),
            "tokens_saved": (
                before["resources"]["total_tokens"]
                - after["resources"]["total_tokens"]
            ),
            "lost_success": before["complete"] and not after["complete"],
        })
    return {
        "experiment": "Chapter 5 futility comparison",
        "mode": baseline["mode"],
        "ticket_id": baseline["ticket_id"],
        "budget": baseline["budget"],
        "pricing_usd_per_million": baseline["pricing_usd_per_million"],
        "max_no_progress_iterations": 2,
        "pairs": pairs,
        "delayed_success_tolerance_3": delayed,
    }


if __name__ == "__main__":
    print(json.dumps(run_comparison(), indent=2, default=str))
