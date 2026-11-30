"""Compare first-draft responses with reflection using DB-001.

This example shows how reflection gives an agent an opportunity
to review its initial response, identify missing evidence, and
revise the response when necessary.

We compare three situations: reflection corrects an unsupported
answer, adds no benefit to an already supported answer, and
fails when the critique misses an error.

A deterministic test model reproduces these situations.
Offline checks evaluate the results after execution, not inside
the loop. Reflection is not independent verification.
"""
from __future__ import annotations

import json
from collections import deque
from dataclasses import asdict
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]

from demo_support import investigation_decisions, premature_decisions
from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.harness import StarterHarness
from loop_engineering.instrumented_loop import run_instrumented_loop
from loop_engineering.llm import LanguageModel
from loop_engineering.loop_state import LoopState
from loop_engineering.reflection_loop import ReflectedLoopState, run_reflection_loop
from loop_engineering.types import (
    DraftDecision, DraftResponse, ModelRequest, ReflectionFeedback, ToolCall,
)


class ScriptedReflectionModel(LanguageModel):
    """Replay initial decisions and provide controlled critique feedback.

    The test model can intentionally miss an error to show that
    reflection alone does not verify a draft.
    """

    def __init__(self, scenario: str, *, miss_issue: bool = False) -> None:
        self.initial = deque(
            premature_decisions() if scenario == "premature" else investigation_decisions()
        )
        self.miss_issue = miss_issue
        self.requests: list[ModelRequest] = []

    def decide(self, request: ModelRequest):
        """Return a scripted action, critique, or revision for this request."""
        self.requests.append(request)
        if request.instructions.startswith("Critique the proposed draft"):
            obs = self._observations(request.input_text)
            draft = self._proposed_draft(request.input_text)
            if self.miss_issue:
                return ReflectionFeedback()
            if draft["category"] == "MAPPING_CONFIGURATION" and not any(
                o["source"] == "inspect_rejected_records" for o in obs
            ):
                return ReflectionFeedback(
                    issues=("The mapping diagnosis lacks rejected-record evidence.",),
                    follow_up_actions=(
                        ToolCall("inspect_rejected_records", {"run_id": "run_001"}),
                        ToolCall("search_documentation", {"query": "signup_date invalid rejected"}),
                    ),
                )
            return ReflectionFeedback()
        if request.instructions.startswith("Revise the proposed draft"):
            return DraftDecision(self._revise(self._observations(request.input_text)))
        if not self.initial:
            raise ValueError("No scripted initial decision remains")
        return self.initial.popleft()

    @staticmethod
    def _observations(text: str):
        result = []
        for line in text.splitlines():
            if line.startswith("- "):
                source, separator, payload = line[2:].partition(": ")
                if separator:
                    result.append({"source": source, "data": json.loads(payload)})
        return result

    @staticmethod
    def _proposed_draft(text: str):
        line = next(line for line in text.splitlines()
                    if line.startswith("Proposed draft: "))
        return json.loads(line.partition(": ")[2])

    @staticmethod
    def _revise(observations):
        """Build a corrected draft using the newly collected evidence."""
        summary = next(o["data"] for o in observations
                       if o["source"] == "inspect_sync_run")
        records = next(o["data"]["rejected_records"] for o in observations
                       if o["source"] == "inspect_rejected_records")
        refs = {
            m["citation"] for o in observations if o["source"] == "search_documentation"
            for m in o["data"]["matches"]
        }
        date_ref = "source-data-requirements#signup-date"
        independent_ref = "sync-behavior-and-outcomes#independent-record-outcomes"
        if not {date_ref, independent_ref} <= refs:
            raise ValueError("Needed documentation was not collected")
        if {r["failure"]["type"] for r in records} != {"INVALID_VALUE"}:
            raise ValueError("Unsupported failure types for this test policy")
        details = "; ".join(
            f"{r['record_id']} has invalid signup_date {r['fields']['signup_date']!r}"
            for r in records
        )
        return DraftResponse(
            category="SOURCE_DATA",
            customer_reply=(
                f"{summary['succeeded']} of {summary['processed']} records synchronized. "
                f"{details}. The valid records succeeded independently; the rejected "
                "records did not prevent the other records from synchronizing. "
                "No repairs or reruns were performed."
            ),
            citations=(date_ref, independent_ref),
        )


def offline_checks(draft: DraftResponse) -> dict[str, bool]:
    """Offline reference checks; not a verifier inside the runtime loop."""
    reply = draft.customer_reply.lower()
    return {
        "category": draft.category == "SOURCE_DATA",
        "counts": ("eight records" in reply or "8 of 10" in reply),
        "both_records": all(name in reply for name in ("r009", "r010")),
        "invalid_dates": all(s in reply for s in ("signup_date", "unknown", "not-a-date")),
        "independent_successes": "independent" in reply,
        "date_rule_citation": "source-data-requirements#signup-date" in draft.citations,
        "independent_citation": (
            "sync-behavior-and-outcomes#independent-record-outcomes" in draft.citations
        ),
        "no_unsupported_mapping_cause": "mapping" not in reply,
    }


def run_one(scenario: str, strategy: str, *, miss_issue: bool = False):
    """Run a scenario with fresh state and report the resulting checks."""
    if scenario not in ("premature", "supported") or strategy not in ("baseline", "reflection"):
        raise ValueError("Unknown scenario or strategy")
    store = DataBridgeStore(CODE / "data")
    ticket = store.load_ticket("DB-001")
    model = ScriptedReflectionModel(scenario, miss_issue=miss_issue)
    harness = StarterHarness(SupportAgent(model), DataBridgeTools(store))
    events = []
    if strategy == "baseline":
        state = LoopState(ticket)
        draft = run_instrumented_loop(harness, state, events.append)
        initial_draft, concerns = draft, ()
    else:
        state = ReflectedLoopState(ticket)
        draft = run_reflection_loop(harness, state, events.append)
        initial_draft, concerns = state.initial_draft, state.feedback.issues
    finished = [event for event in events if event["event"] == "step_finished"]
    checks = offline_checks(draft)
    return {
        "scenario": scenario, "strategy": strategy, "miss_issue": miss_issue,
        "model_calls": len(model.requests),
        "tool_calls": sum(e["result_kind"] == "observation" for e in finished),
        "harness_steps": state.iteration,
        "context_characters": sum(len(r.instructions) + len(r.input_text)
                                  for r in model.requests),
        "initial_draft": asdict(initial_draft), "final_draft": asdict(draft),
        "critique_issues": list(concerns), "offline_checks": checks,
        "offline_checks_passed": sum(checks.values()),
        "operations": [e["operation"] for e in finished], "events": events,
        "model_requests": [asdict(r) for r in model.requests],
        "end_reason": events[-1].get("reason"),
    }


def main():
    runs = [run_one(scenario, strategy)
            for scenario in ("premature", "supported")
            for strategy in ("baseline", "reflection")]
    runs.append(run_one("premature", "reflection", miss_issue=True))
    for r in runs:
        print(
            f"{r['scenario']} / {r['strategy']}"
            f"{' (missed critique)' if r['miss_issue'] else ''}: "
            f"{r['model_calls']} model calls, {r['tool_calls']} tools, "
            f"{r['offline_checks_passed']}/8 checks, "
            f"{r['context_characters']} context chars, {r['end_reason']}"
        )
    print("Critique is model feedback, not independent verification.")


if __name__ == "__main__":
    main()
