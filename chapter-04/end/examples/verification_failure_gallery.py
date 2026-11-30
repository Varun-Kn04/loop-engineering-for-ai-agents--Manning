"""Demonstrate the limitations of verification and correction.

Introduced in Chapter 4 (Section 4.6), this example illustrates
three failure modes:

- An incomplete answer passes verification.
- Correction removes useful content along with unsupported claims.
- An incorrect judge accepts a contradictory claim.

The maker's revisions and the judge's decisions are predetermined.
Separate reference assessments demonstrate why passing all
implemented checks does not establish task completion.

These controlled examples illustrate failure mechanisms.
They do not measure live-model failure rates.
"""

import json
from dataclasses import asdict

from examples.feedback_correction_comparison import (
    ROOT,
    GOOD,
    BAD,
    DATE,
    INDEPENDENT,
)
from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.harness import StarterHarness
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.reflection_loop import ReflectedLoopState
from loop_engineering.types import ClaimSupportDecision, DraftDecision, DraftResponse
from loop_engineering.verified_loop import run_feedback_correction


def evaluate() -> dict:
    """Demonstrate three controlled verification failure modes."""
    store = DataBridgeStore(ROOT / "data")
    ticket = store.load_ticket("DB-001")

    detailed = DraftResponse(
        category="SOURCE_DATA",
        customer_reply=(
            "Ten records were processed and eight succeeded. Two were rejected "
            "because their signup_date values were invalid. "
            "Rejected records are retried every hour."
        ),
        citations=(DATE,),
    )
    supported = ClaimSupportDecision(
        "PASS", "The date requirement supports rejection."
    )
    incomplete = DraftResponse(
        category="SOURCE_DATA",
        customer_reply="DataBridge processes records independently.",
        citations=(INDEPENDENT,),
    )

    cases = (
        # A supported factual statement can still fail to answer
        # the customer's question.
        (
            "incomplete_answer",
            incomplete,
            None,
            [
                ClaimSupportDecision(
                    "PASS",
                    "The cited passage supports independent record processing.",
                ),
            ],
            "Does not explain the two missing records in this run.",
        ),
        # Correction can remove unsupported claims while also
        # discarding information needed to resolve the ticket.
        (
            "loss_of_useful_content",
            detailed,
            GOOD,
            [
                ClaimSupportDecision(
                    "INCONCLUSIVE", "No evidence establishes hourly retries."
                ),
                supported,
            ],
            "Removes the unsupported assertion but also the ticket-specific explanation.",
        ),
        # Deliberately script an incorrect PASS to demonstrate
        # how judge errors propagate through the workflow.
        (
            "incorrect_judge",
            BAD,
            None,
            [
                ClaimSupportDecision(
                    "PASS", "All material factual claims are supported."
                ),
            ],
            "Contradicts documentation stating that records are processed independently.",
        ),
    )

    rows = []
    for name, draft, revision, judgments, reference in cases:
        maker = ScriptedLanguageModel(
            [] if revision is None else [DraftDecision(revision)]
        )
        judge = ScriptedLanguageModel(judgments)
        outcome = run_feedback_correction(
            StarterHarness(SupportAgent(maker), DataBridgeTools(store)),
            ReflectedLoopState(ticket),
            draft,
            judge,
            lambda event: None,
            instruction_version="evidence-aware",
        )

        # Record the author-defined reference assessment separately
        # from runtime verification. It does not influence execution.
        rows.append({
            "case": name,
            "initial_draft": asdict(draft),
            "outcome": asdict(outcome),
            "initial_pass": outcome.initial_report.all_checks_pass,
            "final_pass": outcome.all_checks_pass,
            "reference_acceptable": False,
            "reference_reason": reference,
            "maker_calls": len(maker.requests),
            "judge_calls": len(judge.requests),
        })

    return {
        "mode": "scripted demonstration, not live-model evaluation",
        "cases": rows,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
