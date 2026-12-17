"""Evaluate staged task completion with live model checkers.

Keep reference labels outside model requests and record errors, skipped
stages, and resource usage separately. Six fictional cases are insufficient
to establish general accuracy.

Chapter 5, Section 5.2.
"""
import argparse
import json
import os
import time
from dataclasses import asdict
from pathlib import Path

from examples.acceptance_cases import CASES
from examples.defining_done import ROOT
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.llm.base import LanguageModel
from loop_engineering.llm.openai_acceptance import OpenAIAcceptanceModel
from loop_engineering.llm.openai_claim_support import OpenAIClaimSupportModel
from loop_engineering.task_completion import evaluate_completion


class MeasuredModel(LanguageModel):
    """Measure attempted model-interface calls, not hidden provider retries."""

    def __init__(self, delegate: LanguageModel) -> None:
        self.delegate = delegate
        self.calls = []

    def decide(self, request):
        start = time.perf_counter()
        try:
            return self.delegate.decide(request)
        finally:
            self.calls.append({
                "latency_ms": round((time.perf_counter() - start) * 1000),
                "usage": dict(getattr(self.delegate, "last_usage", {})),
            })


def evaluate(claim_model: LanguageModel, acceptance_model: LanguageModel) -> dict:
    """Compare staged live evaluation against the fixed offline references."""
    store = DataBridgeStore(ROOT / "data")
    ticket = store.load_ticket("DB-001")
    spec = sync_explanation_spec(ticket)
    ids = tuple(r.requirement_id for r in spec.completion_requirements)
    rows = []
    for case in CASES:
        # Per-case wrappers prevent skipped stages from inheriting prior usage.
        claim = MeasuredModel(claim_model)
        acceptance = MeasuredModel(acceptance_model)
        start = time.perf_counter()
        result = evaluate_completion(spec, case.draft, ticket, store, claim, acceptance)
        elapsed = round((time.perf_counter() - start) * 1000)
        claim_result = result.verification.claim_support
        report = result.acceptance
        error = report.error if report else None
        # Exclude execution errors reported as INCONCLUSIVE from accuracy scores.
        if claim_result and claim_result.status == "INCONCLUSIVE" and claim_result.finding in {
            "Model-based check unavailable", "Checker returned the wrong decision type",
            "Checker returned an invalid judgment", "Citations must resolve before support review",
            "Cited evidence is unavailable", "Trusted run reference unavailable",
            "Trusted runtime evidence unavailable",
        }:
            error = claim_result.finding
        deterministic = result.verification.deterministic
        if any(r.status == "INCONCLUSIVE" for r in (deterministic.category, deterministic.citations)):
            error = "Deterministic evidence unavailable or unsupported"
        judgments = []
        if report is not None and report.error is None and case.reference_requirements is not None:
            references = dict(zip(ids, case.reference_requirements, strict=True))
            judgments = [
                {
                    "requirement_id": j.requirement_id,
                    "reference": references[j.requirement_id],
                    "judgment": j.status,
                    "finding": j.finding,
                    "correct": j.status == references[j.requirement_id],
                }
                for j in report.judgments
            ]
        rows.append({
            "case_id": case.case_id,
            "draft": asdict(case.draft),
            "reference_complete": case.reference_complete,
            "reference_rationale": case.rationale,
            "reference_requirements": (
                dict(zip(ids, case.reference_requirements, strict=True))
                if case.reference_requirements is not None else None
            ),
            "verification": asdict(result.verification),
            "verification_pass": result.verification.all_checks_pass,
            "acceptance": asdict(report) if report is not None else None,
            "acceptance_skipped": report is None,
            "requirement_comparison": judgments,
            "task_complete": result.complete,
            "execution_error": error,
            "correct": result.complete == case.reference_complete if error is None else None,
            "latency_ms": elapsed,
            "claim_calls": claim.calls,
            "acceptance_calls": acceptance.calls,
        })
        # Stop on execution failure rather than repeatedly calling a broken API.
        if error is not None:
            break

    scored = [r for r in rows if r["execution_error"] is None]
    judgments = [j for r in scored for j in r["requirement_comparison"]]
    calls = [c for r in rows for c in r["claim_calls"] + r["acceptance_calls"]]
    # Unknown token usage is not silently treated as zero.
    def token_total(key):
        values = [c["usage"].get(key) for c in calls]
        return sum(values) if all(isinstance(v, int) for v in values) else None

    return {
        "experiment": "Chapter 5 staged acceptance live evaluation",
        "claim_model": getattr(claim_model, "model", type(claim_model).__name__),
        "acceptance_model": getattr(acceptance_model, "model", type(acceptance_model).__name__),
        "cases": rows,
        "planned_cases": len(CASES),
        "scored_cases": len(scored),
        "experiment_complete": len(scored) == len(CASES),
        "task_correct": sum(r["correct"] for r in scored),
        "baseline_correct": sum(r["verification_pass"] == r["reference_complete"] for r in scored),
        "baseline_false_completion": sum(r["verification_pass"] and not r["reference_complete"] for r in scored),
        "false_completion": sum(r["task_complete"] and not r["reference_complete"] for r in scored),
        "false_rejection": sum(not r["task_complete"] and r["reference_complete"] for r in scored),
        "requirement_correct": sum(j["correct"] for j in judgments),
        "requirement_scored": len(judgments),
        "requirement_reference_total": sum(len(c.reference_requirements or ()) for c in CASES),
        "acceptance_skipped": sum(r["acceptance_skipped"] for r in rows),
        "claim_model_calls": sum(len(r["claim_calls"]) for r in rows),
        "acceptance_model_calls": sum(len(r["acceptance_calls"]) for r in rows),
        "total_input_tokens": token_total("input_tokens"),
        "total_output_tokens": token_total("output_tokens"),
        "total_latency_ms": sum(r["latency_ms"] for r in rows),
        "note": "Author-labeled fictional cases; staged requirement scores are conditional on reaching acceptance.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gpt-5-mini")
    parser.add_argument("--output", type=Path, default=Path("acceptance-live-results.json"))
    args = parser.parse_args()
    if not os.getenv("OPENAI_API_KEY"):
        parser.error("Set OPENAI_API_KEY privately in the environment")
    report = evaluate(
        OpenAIClaimSupportModel(args.model), OpenAIAcceptanceModel(args.model)
    )
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, indent=2))
    print(f"Results: {args.output}")
    if not report["experiment_complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
