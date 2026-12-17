"""Evaluate feedback-driven correction with live model checkers.

Compare original, improved, and evidence-aware configurations using five
drafts, one correction attempt, and at most one additional read-only action.
Record failures and resource usage separately from verification outcomes.

Chapter 4, Section 4.5.4.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

from examples.feedback_correction_comparison import (
    GOOD,
    WRONG,
    BAD,
    UNCERTAIN,
    MISSING,
)
from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.harness import StarterHarness
from loop_engineering.llm.base import LanguageModel
from loop_engineering.llm.openai_repair import OpenAIRepairModel
from loop_engineering.llm.openai_claim_support import OpenAIClaimSupportModel
from loop_engineering.reflection_loop import ReflectedLoopState
from loop_engineering.types import ModelDecision, ModelRequest, ToolCall
from loop_engineering.verified_loop import run_feedback_correction

# Reuse the drafts from the scripted correction experiment.
# Replace the scripted new-error case with a missing-citation case.
CASES = (
    ("supported", GOOD),
    ("wrong_category", WRONG),
    ("contradiction", BAD),
    ("insufficient_evidence", UNCERTAIN),
    ("missing_citation", MISSING),
)


class RecordedModel(LanguageModel):
    """Record requests, decisions, latency, and usage exposed by the adapter."""

    def __init__(
        self, model: OpenAIRepairModel | OpenAIClaimSupportModel
    ) -> None:
        self.model = model
        self.calls: list[dict] = []

    def decide(self, request: ModelRequest) -> ModelDecision:
        start = perf_counter()
        record = {"request": asdict(request)}
        try:
            decision = self.model.decide(request)
            record["decision"] = asdict(decision)
            return decision
        except Exception:
            # Record the failed request without suppressing the exception.
            record["error"] = "Model request failed"
            raise
        finally:
            # Retain timing and available usage even if the request fails.
            record["latency_ms"] = round((perf_counter() - start) * 1000)
            record["usage"] = dict(self.model.last_usage)
            self.calls.append(record)


def evaluate(
    maker_model: OpenAIRepairModel,
    judge_model: OpenAIClaimSupportModel,
    version: str = "evidence-aware",
) -> dict:
    """Evaluate five drafts using the selected correction configuration."""
    store = DataBridgeStore(Path(__file__).resolve().parents[1] / "data")
    ticket = store.load_ticket("DB-001")
    rows = []

    for case_id, draft in CASES:
        # Record maker and judge requests separately for each case.
        maker, judge = RecordedModel(maker_model), RecordedModel(judge_model)
        harness = StarterHarness(SupportAgent(maker), DataBridgeTools(store))
        state = ReflectedLoopState(ticket)

        # Prepare the same investigation evidence for every case
        # so differences are not caused by the maker's initial context.
        for action in (
            ToolCall("inspect_sync_run", {"run_id": ticket.sync_run_id}),
            ToolCall("inspect_rejected_records", {"run_id": ticket.sync_run_id}),
            ToolCall(
                "search_documentation",
                {"query": "signup_date invalid rejected"},
            ),
        ):
            step = harness.handle_decision(ticket, action)
            if step.kind != "observation" or step.observation is None:
                raise RuntimeError("Experiment evidence preparation failed")
            state.observations.append(step.observation)

        # Execute the selected correction configuration.
        events = []
        result = run_feedback_correction(
            harness,
            state,
            draft,
            judge,
            events.append,
            instruction_version=version,
        )

        # Retain verification reports and execution measurements.
        rows.append({
            "case_id": case_id,
            "initial_draft": asdict(draft),
            "outcome": asdict(result),
            "initial_pass": result.initial_report.all_checks_pass,
            "final_pass": result.all_checks_pass,
            "maker_calls": maker.calls,
            "judge_calls": judge.calls,
            "events": events,
            "manual_review": None,
        })

    return {
        "experiment": "live feedback correction",
        "instruction_version": version,
        "maker_model": maker_model.model,
        "judge_model": judge_model.model,
        "cases": rows,
        "initial_passes": sum(r["initial_pass"] for r in rows),
        "final_passes": sum(r["final_pass"] for r in rows),
        "note": (
            "Verifier passes are not independent task-success labels. "
            "Manual review required."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gpt-5-mini")
    parser.add_argument(
        "--version",
        choices=("original", "improved", "evidence-aware"),
        default="evidence-aware",
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = evaluate(
        OpenAIRepairModel(args.model),
        OpenAIClaimSupportModel(args.model),
        args.version,
    )
    if args.output is None:
        args.output = Path(f"live-correction-{args.version}-results.json")
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, indent=2))
    print("Results:", args.output)


if __name__ == "__main__":
    main()
