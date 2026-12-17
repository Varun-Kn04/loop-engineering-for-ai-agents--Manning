"""Reason-act demonstration on two versions of the same support ticket.

A small, hand-coded test model chooses its next action from observations.
It is not a live LLM and makes no claim about real-model reliability.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CASES_ROOT = ROOT / "data" / "scenarios"

from demo_support import DemoHarness  # noqa: E402
from loop_engineering.agent import SupportAgent  # noqa: E402
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools  # noqa: E402
from loop_engineering.instrumented_loop import run_instrumented_loop  # noqa: E402
from loop_engineering.llm import LanguageModel  # noqa: E402
from loop_engineering.loop_state import LoopState  # noqa: E402
from loop_engineering.types import (  # noqa: E402
    DraftDecision,
    DraftResponse,
    ModelDecision,
    ModelRequest,
    ToolCall,
)

CASE_NAMES = ("source_data", "mapping")
EXPECTED_CATEGORY = {
    "source_data": "SOURCE_DATA",
    "mapping": "MAPPING_CONFIGURATION",
}


class ObservationSensitiveTestModel(LanguageModel):
    """Choose one next action based on observations from the last step.

    This hand-written policy makes the demonstration repeatable.
    It is not a measure of LLM reasoning quality.
    """

    def __init__(self) -> None:
        self.requests: list[ModelRequest] = []

    def decide(self, request: ModelRequest) -> ModelDecision:
        self.requests.append(request)
        observations = self._observations(request)
        run_id = next(
            line.split(": ", 1)[1]
            for line in request.input_text.splitlines()
            if line.startswith("Trusted sync run: ")
        )

        if "inspect_sync_run" not in observations:
            return ToolCall("inspect_sync_run", {"run_id": run_id})
        if "inspect_rejected_records" not in observations:
            return ToolCall("inspect_rejected_records", {"run_id": run_id})

        failed_records = observations["inspect_rejected_records"]["rejected_records"]
        failure_types = {record["failure"]["type"] for record in failed_records}
        mapping_failure = failure_types == {"MAPPING_FAILURE"}

        if "search_documentation" not in observations:
            query = (
                "mapping required destination field"
                if mapping_failure
                else "signup_date required rejected"
            )
            return ToolCall("search_documentation", {"query": query})

        citations = {
            match["citation"]
            for match in observations["search_documentation"]["matches"]
        }
        required_citation = (
            "field-mapping-rules#required-mapping"
            if mapping_failure
            else "source-data-requirements#signup-date"
        )
        if required_citation not in citations:
            raise ValueError("Expected documentation was not retrieved")

        run_summary = observations["inspect_sync_run"]
        reasons = [
            f"{r['record_id']}: {r['failure']['type']}"
            for r in failed_records
        ]
        reply = (
            f"{run_summary['succeeded']} of {run_summary['processed']} "
            f"records synchronized. Failures: {'; '.join(reasons)}. "
            + (
                "The required destination mapping is missing."
                if mapping_failure
                else "The signup_date source values are invalid."
            )
        )
        return DraftDecision(DraftResponse(
            category="MAPPING_CONFIGURATION" if mapping_failure else "SOURCE_DATA",
            customer_reply=reply,
            citations=(required_citation,),
        ))

    @staticmethod
    def _observations(request: ModelRequest) -> dict[str, dict[str, Any]]:
        observations: dict[str, dict[str, Any]] = {}
        for line in request.input_text.splitlines():
            if not line.startswith("- "):
                continue
            name, separator, payload = line[2:].partition(": ")
            if separator:
                observations[name] = json.loads(payload)
        return observations


def run_case(case_name: str) -> dict[str, Any]:
    """Run the existing reason-act loop against one ticket variant."""
    if case_name not in CASE_NAMES:
        raise ValueError(f"Unknown scenario: {case_name}")

    store = DataBridgeStore(CASES_ROOT / case_name)
    ticket = store.load_ticket("DB-002")
    model = ObservationSensitiveTestModel()
    harness = DemoHarness(SupportAgent(model), DataBridgeTools(store), max_steps=6)
    state = LoopState(ticket)
    events: list[dict[str, Any]] = []
    draft = run_instrumented_loop(harness, state, events.append)

    result = {
        "scenario": case_name,
        "model": "ObservationSensitiveTestModel (deterministic, not an LLM)",
        "model_calls": len(model.requests),
        "tool_calls": sum(r.kind == "observation" for r in harness.results),
        "iterations": state.iteration,
        "context_characters": sum(
            len(req.instructions) + len(req.input_text) for req in model.requests
        ),
        "search_query": harness.results[2].decision.arguments["query"],
        "draft": asdict(draft),
        "offline_category_match": draft.category == EXPECTED_CATEGORY[case_name],
        "operations": [
            r.decision.name if isinstance(r.decision, ToolCall) else "draft_response"
            for r in harness.results
        ],
        "stop_reason": events[-1].get("reason"),
        "first_observation": asdict(harness.results[0].observation),
        "model_requests": [asdict(req) for req in model.requests],
        "trace": events,
    }
    return result


def main() -> None:
    results = [run_case(case_name) for case_name in CASE_NAMES]
    assert results[0]["first_observation"] == results[1]["first_observation"]
    assert results[0]["search_query"] != results[1]["search_query"]
    for result in results:
        assert result["offline_category_match"]
        assert result["model_calls"] == 4
        assert result["tool_calls"] == 3
        assert result["stop_reason"] == "draft_returned"
        print(
            result["scenario"], result["draft"]["category"],
            f"model calls={result['model_calls']}",
            f"tool calls={result['tool_calls']}",
            f"context chars={result['context_characters']}",
            f"query={result['search_query']!r}",
        )
    print("The same first observation led to different documentation searches.")
    print("These are deterministic test decisions")


if __name__ == "__main__":
    main()
