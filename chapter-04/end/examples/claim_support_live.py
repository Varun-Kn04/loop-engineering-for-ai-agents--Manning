"""Evaluate claim-support verification using a live language model.

Introduced in Chapter 4 (Section 4.4.3), this experiment evaluates
the same nine cases used in the scripted comparison.

The judge receives the customer reply and cited documentation.
Reference judgments are used only to evaluate the returned results.

The experiment records verification outcomes, token usage, and
latency. It requires a live model API and is not part of the
automated test suite.

OpenAI is used as an example provider. Other capable models can
be evaluated using an appropriate LanguageModel adapter that also
exposes the model name and token usage for this experiment.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from examples.claim_support_cases import CASES
from loop_engineering.claim_support_verification import verify_claim_support
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.llm.openai_claim_support import OpenAIClaimSupportModel

ROOT = Path(__file__).resolve().parents[1]


def evaluate(model: OpenAIClaimSupportModel) -> dict:
    """Evaluate the judge against the nine reference cases."""
    store = DataBridgeStore(ROOT / "data")
    cases = []
    execution_error = None

    for case in CASES:
        # Measure the entire verification call, including evidence
        # preparation and validation of the returned judgment.
        start = time.perf_counter()
        result = verify_claim_support(case.draft, store, model)
        elapsed_ms = round((time.perf_counter() - start) * 1000)
        usage = dict(model.last_usage)

        # An unavailable or invalid judgment is not an evaluated case.
        # Keep execution failures separate from legitimate INCONCLUSIVE
        # judgments, even when the reference label is INCONCLUSIVE.
        if result.status == "INCONCLUSIVE" and result.finding in (
            "Model-based check unavailable",
            "Checker returned the wrong decision type",
            "Checker returned an invalid judgment",
            "Citations must resolve before support review",
            "Cited evidence is unavailable",
        ):
            # Evidence preparation failures occur before a model call;
            # do not attribute usage from a previous request to them.
            if result.finding in (
                "Citations must resolve before support review",
                "Cited evidence is unavailable",
            ):
                usage = {}
            execution_error = {
                "case_id": case.case_id,
                "reason": result.finding,
                "latency_ms": elapsed_ms,
                "usage": usage,
            }
            break

        # Compare the judgment with the reference only after verification.
        cases.append({
            "case_id": case.case_id,
            "reference": case.reference,
            "judgment": result.status,
            "finding": result.finding,
            "correct": result.status == case.reference,
            "latency_ms": elapsed_ms,
            "usage": usage,
        })

    complete = execution_error is None and len(cases) == len(CASES)

    # Count resource usage from every attempted request, including a
    # failed request when token usage was available.
    usage_records = [case["usage"] for case in cases]
    if execution_error is not None:
        usage_records.append(execution_error["usage"])

    return {
        "experiment": "claim support live model evaluation",
        "model": model.model,
        "cases": cases,
        "complete": complete,
        "execution_error": execution_error,
        "correct": sum(c["correct"] for c in cases),
        "total": len(cases),
        "false_passes": sum(
            c["judgment"] == "PASS" and c["reference"] != "PASS"
            for c in cases
        ),
        "false_failures": sum(
            c["judgment"] == "FAIL" and c["reference"] != "FAIL"
            for c in cases
        ),
        "total_input_tokens": sum(
            usage.get("input_tokens") or 0 for usage in usage_records
        ),
        "total_output_tokens": sum(
            usage.get("output_tokens") or 0 for usage in usage_records
        ),
        "note": "Nine author-labeled fictional cases; not a general accuracy estimate.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gpt-5-mini")
    parser.add_argument(
        "--output", type=Path, default=Path("claim-support-live-results.json")
    )
    args = parser.parse_args()
    if not os.getenv("OPENAI_API_KEY"):
        parser.error("OPENAI_API_KEY is required; never put keys in source or arguments")
    report = evaluate(OpenAIClaimSupportModel(model=args.model))
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "model": report["model"],
        "complete": report["complete"],
        "execution_error": report["execution_error"],
        "correct": report["correct"],
        "total": report["total"],
        "false_passes": report["false_passes"],
        "false_failures": report["false_failures"],
        "output": str(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
