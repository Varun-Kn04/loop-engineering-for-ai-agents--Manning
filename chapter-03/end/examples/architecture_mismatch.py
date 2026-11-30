"""Demonstrate an architecture mismatch using DB-002.

This example compares reason-act with a fixed upfront plan.
Both investigate the same two failure scenarios using identical
tools, harness rules, and deterministic decision logic.

Reason-act chooses its documentation search after inspecting
the rejected records. The fixed plan selects source-data
documentation before knowing the failure type.

The comparison shows that a plan can execute successfully
while leaving the investigation incomplete. Offline checks
identify missing evidence, but the loop does not use them
to verify completion.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

CODE = Path(__file__).resolve().parents[1]
CASES = CODE / "data" / "scenarios"

from loop_engineering.agent import SupportAgent  # noqa: E402
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools  # noqa: E402
from loop_engineering.harness import StarterHarness  # noqa: E402
from loop_engineering.instrumented_loop import run_instrumented_loop  # noqa: E402
from loop_engineering.llm import LanguageModel  # noqa: E402
from loop_engineering.loop_state import LoopState  # noqa: E402
from loop_engineering.plan_then_execute import PlannedLoopState, run_plan_then_execute  # noqa: E402
from loop_engineering.types import (  # noqa: E402
    DraftDecision, DraftResponse, ModelDecision, ModelRequest, PlanDecision, ToolCall,
)

SOURCE_QUERY = "date validation calendar YYYY-MM-DD"
MAPPING_QUERY = "mapping required destination field"
REFERENCE = {
    "source_data": ("SOURCE_DATA", "source-data-requirements#signup-date"),
    "mapping": ("MAPPING_CONFIGURATION", "field-mapping-rules#required-mapping"),
}


class SharedMismatchPolicy(LanguageModel):
    """One policy, changing only *when* it can inspect the observations.

    The upfront plan takes the plausible, but unverified, source-data path.
    The stepwise strategy may select based on record-level evidence.
    The draft rule is identical and never invents an unretrieved citation.
    """

    def __init__(self) -> None:
        self.requests: list[ModelRequest] = []

    def decide(self, request: ModelRequest) -> ModelDecision:
        self.requests.append(request)
        observations = self.observations(request.input_text)
        run_id = next(
            line.partition(": ")[2]
            for line in request.input_text.splitlines()
            if line.startswith("Trusted sync run: ")
        )
        if request.instructions.startswith("Propose an ordered read-only"):
            # Before observing the failures there is no basis for choosing
            # the mapping path; this intentionally *simple* plan follows the
            # source-data hypothesis. It succeeds on A_source, not A_mapping.
            return PlanDecision((
                ToolCall("inspect_sync_run", {"run_id": run_id}),
                ToolCall("inspect_rejected_records", {"run_id": run_id}),
                ToolCall("search_documentation", {"query": SOURCE_QUERY}),
            ))
        if request.instructions.startswith("Draft a support reply"):
            return DraftDecision(self.draft(observations))
        if "inspect_sync_run" not in observations:
            return ToolCall("inspect_sync_run", {"run_id": run_id})
        if "inspect_rejected_records" not in observations:
            return ToolCall("inspect_rejected_records", {"run_id": run_id})
        if "search_documentation" not in observations:
            return ToolCall("search_documentation", {
                "query": MAPPING_QUERY if self.mapping_failure(observations)
                else SOURCE_QUERY
            })
        return DraftDecision(self.draft(observations))

    @staticmethod
    def observations(input_text: str) -> dict[str, dict[str, Any]]:
        """Read earlier tool observations from the model request."""
        observed = {}
        for line in input_text.splitlines():
            if line.startswith("- "):
                tool, sep, payload = line[2:].partition(": ")
                if sep:
                    observed[tool] = json.loads(payload)
        return observed

    @staticmethod
    def mapping_failure(observations: dict[str, dict[str, Any]]) -> bool:
        """Distinguish mapping failures from source-data failures."""
        records = observations["inspect_rejected_records"]["rejected_records"]
        types = {record["failure"]["type"] for record in records}
        if types == {"MAPPING_FAILURE"}:
            return True
        if types == {"INVALID_VALUE"}:
            return False
        raise ValueError("This controlled experiment expects one known failure type")

    @classmethod
    def draft(cls, obs: dict[str, dict[str, Any]]) -> DraftResponse:
        """Draft from collected evidence without inventing missing citations."""
        summary = obs["inspect_sync_run"]
        rejected = obs["inspect_rejected_records"]["rejected_records"]
        mapping = cls.mapping_failure(obs)
        category = "MAPPING_CONFIGURATION" if mapping else "SOURCE_DATA"
        citation = (
            "field-mapping-rules#required-mapping" if mapping
            else "source-data-requirements#signup-date"
        )
        available = {
            m["citation"]
            for m in obs["search_documentation"]["matches"]
        }
        details = "; ".join(
            f"{r['record_id']}: {r['failure']['type']}" for r in rejected
        )
        if citation not in available:
            # Do not fabricate a citation or call this task completed.
            return DraftResponse(
                category=category,
                customer_reply=(
                    f"{summary['succeeded']} of {summary['processed']} records synchronized; "
                    f"{details}. The product records indicate {category}, but the "
                    "corresponding documentation was not retrieved. Further "
                    "investigation is needed before giving a supported explanation."
                ),
                citations=(),
            )
        explanation = (
            "The required destination mapping is missing."
            if mapping else "The signup_date source values are invalid."
        )
        return DraftResponse(
            category=category,
            customer_reply=(
                f"{summary['succeeded']} of {summary['processed']} records synchronized. "
                f"Failures: {details}. {explanation}"
            ),
            citations=(citation,),
        )


def offline_checks(case: str, draft: DraftResponse) -> dict[str, bool]:
    """Offline criteria only; the execution loop does not call this."""
    category, citation = REFERENCE[case]
    return {
        "category": draft.category == category,
        "identifies_both_records": all(
            record_id in draft.customer_reply for record_id in ("r201", "r202")
        ),
        "correct_run_count": "0 of 2" in draft.customer_reply,
        "supporting_citation": citation in draft.citations,
        "supported_explanation": (
            "further investigation is needed" not in draft.customer_reply.lower()
            and (
                ("mapping is missing" in draft.customer_reply.lower())
                if case == "mapping" else
                ("source values are invalid" in draft.customer_reply.lower())
            )
        ),
    }


def run_one(case: str, strategy: str) -> dict[str, Any]:
    """Run one case with fresh state and evaluate its result offline."""
    if case not in REFERENCE or strategy not in ("reason_act", "fixed_plan"):
        raise ValueError("Unknown case or strategy")
    store = DataBridgeStore(CASES / case)
    ticket = store.load_ticket("DB-002")
    model = SharedMismatchPolicy()
    harness = StarterHarness(SupportAgent(model), DataBridgeTools(store))
    events: list[dict[str, Any]] = []
    if strategy == "reason_act":
        state = LoopState(ticket)
        draft = run_instrumented_loop(harness, state, events.append)
        plan = None
    else:
        state = PlannedLoopState(ticket)
        draft = run_plan_then_execute(
            harness, state, events.append, max_demo_actions=6
        )
        plan = [asdict(action) for action in state.plan.actions]
    finished = [e for e in events if e["event"] == "step_finished"]
    checks = offline_checks(case, draft)
    return {
        "case": case, "strategy": strategy,
        "model_calls": len(model.requests),
        "tool_calls": sum(e["result_kind"] == "observation" for e in finished),
        "harness_steps": state.iteration,
        "model_context_characters": sum(
            len(req.instructions) + len(req.input_text) for req in model.requests
        ),
        "planned_actions": plan,
        "search_query": next(
            e["arguments"]["query"] for e in finished
            if e["operation"] == "search_documentation"
        ),
        "first_observation": finished[0]["observation"],
        "draft": asdict(draft),
        "offline_checks": checks,
        "offline_checks_passed": sum(checks.values()),
        "accepted_by_offline_reference": all(checks.values()),
        "end_reason": events[-1].get("reason"),
        "events": events,
    }


def main() -> None:
    runs = [run_one(case, strategy)
            for case in ("source_data", "mapping")
            for strategy in ("reason_act", "fixed_plan")]
    assert all(r["first_observation"] == runs[0]["first_observation"] for r in runs)
    for r in runs:
        print(f"{r['case']} {r['strategy']:>10}: "
              f"{r['model_calls']} model calls, {r['tool_calls']} tools, "
              f"{r['offline_checks_passed']}/5 checks, "
              f"{r['search_query']!r}")
    print("The fixed plan omitted mapping documentation in the mapping case.")
    print("Its draft names the category but explicitly says evidence is missing.")
    print("Offline checks are not runtime verification.")


if __name__ == "__main__":
    main()
