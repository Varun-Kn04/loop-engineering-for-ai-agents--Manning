"""Compare reason-act and plan-then-execute using DB-003.

This example shows how two loop architectures can perform the same
investigation differently. Reason-act asks the model to choose each
action after observing the previous result. Plan-then-execute selects
all three actions upfront and executes them through the harness.

Both approaches use the same simulated data, tools, and deterministic
test model so we can compare their behavior.

The output compares model calls, tool calls, context size, and offline
checks. No live LLM or API key is required.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "data" / "scenarios" / "planning"

from loop_engineering.agent import SupportAgent  # noqa: E402
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools  # noqa: E402
from loop_engineering.harness import StarterHarness  # noqa: E402
from loop_engineering.instrumented_loop import run_instrumented_loop  # noqa: E402
from loop_engineering.llm import LanguageModel  # noqa: E402
from loop_engineering.loop_state import LoopState  # noqa: E402
from loop_engineering.plan_then_execute import (  # noqa: E402
    PlannedLoopState, run_plan_then_execute,
)
from loop_engineering.types import (  # noqa: E402
    DraftDecision, DraftResponse, ModelRequest, ModelDecision,
    PlanDecision, ToolCall,
)


class SharedTestModel(LanguageModel):
    """Apply the same deterministic decision rules in both architectures.

    Planning selects three actions upfront; reason-act chooses one
    action at a time using accumulated observations. Both produce
    the final draft from the same evidence.
    """

    DOC_QUERY = "signup_date required independent rejected"

    def __init__(self) -> None:
        self.requests: list[ModelRequest] = []

    def decide(self, request: ModelRequest) -> ModelDecision:
        self.requests.append(request)
        observations = self._observations(request.input_text)
        run_id = next((line.partition(": ")[2] for line in request.input_text.splitlines()
                       if line.startswith("Trusted sync run: ")), None)
        if run_id is None:
            raise ValueError("trusted sync run required")

        # Planning commits to all three actions before tools return results.
        if request.instructions.startswith("Propose an ordered read-only"):
            return PlanDecision((
                ToolCall("inspect_sync_run", {"run_id": run_id}),
                ToolCall("inspect_rejected_records", {"run_id": run_id}),
                ToolCall("search_documentation", {"query": self.DOC_QUERY}),
            ))
        if request.instructions.startswith("Draft a support reply"):
            return DraftDecision(self._draft(observations))
        # Reason-act chooses the next action from available observations.
        if "inspect_sync_run" not in observations:
            return ToolCall("inspect_sync_run", {"run_id": run_id})
        if "inspect_rejected_records" not in observations:
            return ToolCall("inspect_rejected_records", {"run_id": run_id})
        if "search_documentation" not in observations:
            return ToolCall("search_documentation", {"query": self.DOC_QUERY})
        return DraftDecision(self._draft(observations))

    @staticmethod
    def _observations(input_text: str) -> dict[str, dict[str, Any]]:
        """Read prior tool results from the model-facing context."""
        data: dict[str, dict[str, Any]] = {}
        for line in input_text.splitlines():
            if line.startswith("- "):
                name, sep, payload = line[2:].partition(": ")
                if sep:
                    data[name] = json.loads(payload)
        return data

    @staticmethod
    def _draft(observations: dict[str, dict[str, Any]]) -> DraftResponse:
        """Build the same evidence-based draft for either architecture."""
        summary = observations["inspect_sync_run"]
        failures = observations["inspect_rejected_records"]["rejected_records"]
        citations = {
            match["citation"]
            for match in observations["search_documentation"]["matches"]
        }
        required = (
            "source-data-requirements#signup-date",
            "sync-behavior-and-outcomes#independent-record-outcomes",
        )
        if not set(required) <= citations:
            raise ValueError("documentation does not establish both required rules")
        reasons = []
        for rec in failures:
            if rec["failure"]["type"] == "INVALID_VALUE":
                reasons.append(
                    f"{rec['record_id']} was rejected because signup_date "
                    f"{rec['fields'].get('signup_date')!r} is invalid"
                )
            elif rec["failure"]["type"] == "MISSING_REQUIRED_FIELD":
                reasons.append(
                    f"{rec['record_id']} was rejected because the required "
                    "signup_date field is missing"
                )
            else:
                raise ValueError("Unexpected failure in this controlled scenario")
        reply = (
            f"{summary['succeeded']} of {summary['processed']} records synchronized. "
            + "; ".join(reasons)
            + ". The other two valid records succeeded independently and were not affected."
        )
        return DraftResponse(category="SOURCE_DATA", customer_reply=reply,
                             citations=required)


def offline_checks(draft: DraftResponse) -> dict[str, bool]:
    """Check the final draft after execution, not inside either loop."""
    s = draft.customer_reply.lower()
    return {
        "category": draft.category == "SOURCE_DATA",
        "counts": "2 of 4" in s,
        "invalid_value": "r303" in s and "invalid" in s and "unknown" in s,
        "missing_required": "r304" in s and "missing" in s,
        "unaffected_successes": "independently" in s and "not affected" in s,
        "date_citation": "source-data-requirements#signup-date" in draft.citations,
        "independent_outcomes_citation": (
            "sync-behavior-and-outcomes#independent-record-outcomes" in draft.citations
        ),
    }


def run_one(strategy: str) -> dict[str, Any]:
    """Run one strategy with fresh state, tools, and test model."""
    store = DataBridgeStore(DATA_ROOT)
    ticket = store.load_ticket("DB-003")
    model = SharedTestModel()
    harness = StarterHarness(SupportAgent(model), DataBridgeTools(store))
    events: list[dict[str, Any]] = []
    if strategy == "reason_act":
        state = LoopState(ticket)
        draft = run_instrumented_loop(harness, state, events.append)
        plan = None
    elif strategy == "plan_then_execute":
        state = PlannedLoopState(ticket)
        draft = run_plan_then_execute(harness, state, events.append,
                                      max_demo_actions=6)
        plan = [{"name": a.name, "arguments": a.arguments}
                for a in state.plan.actions]
    else:
        raise ValueError(f"Unknown architecture: {strategy}")
    finished = [e for e in events if e["event"] == "step_finished"]
    checks = offline_checks(draft)
    result = {
        "strategy": strategy,
        "model": "SharedTestModel: deterministic, not a live LLM",
        "model_calls": len(model.requests),
        "tool_calls": sum(e["result_kind"] == "observation" for e in finished),
        "steps": state.iteration,
        "context_characters": sum(len(r.instructions) + len(r.input_text)
                                  for r in model.requests),
        "plan": plan,
        "draft": asdict(draft),
        "offline_checks": checks,
        "all_offline_checks_pass": all(checks.values()),
        "operations": [e["operation"] for e in finished],
        "step_observations": [e["observation"] for e in finished],
        "events": events,
        "model_requests": [asdict(r) for r in model.requests],
        "stop_reason": events[-1].get("reason"),
    }
    return result


def main() -> None:
    results = [run_one("reason_act"), run_one("plan_then_execute")]
    assert all(r["all_offline_checks_pass"] for r in results)
    assert results[0]["draft"] == results[1]["draft"]
    assert results[0]["step_observations"] == results[1]["step_observations"]
    for r in results:
        print(f"{r['strategy']}: {r['model_calls']} model calls, "
              f"{r['tool_calls']} tool calls, "
              f"{r['steps']} harness steps, "
              f"{r['context_characters']} context characters, "
              f"offline checks: {sum(r['offline_checks'].values())}/"
              f"{len(r['offline_checks'])}")
    print("Both strategies returned the same draft and tool observations.")
    print("The plan was supplied by a deterministic policy, not a live model.")


if __name__ == "__main__":
    main()
