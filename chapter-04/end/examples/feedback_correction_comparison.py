"""Compare verification with and without feedback-driven correction.

Introduced in Chapter 4 (Section 4.5.4), this experiment evaluates
five controlled drafts using two approaches:

- Coordinated verification without correction.
- Coordinated verification followed by one correction attempt
  and re-verification.

The maker's revisions and the judge's decisions are predetermined.
The experiment tests the correction workflow, not a language
model's ability to correct its own work.
"""
import json
from dataclasses import asdict
from pathlib import Path

from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.draft_verification import verify_draft_with_claim_support
from loop_engineering.harness import StarterHarness
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.reflection_loop import ReflectedLoopState
from loop_engineering.types import (
    ClaimSupportDecision,
    DraftDecision,
    DraftResponse,
)
from loop_engineering.verified_loop import run_feedback_correction

ROOT = Path(__file__).resolve().parents[1]
DATE = "source-data-requirements#signup-date"
INDEPENDENT = "sync-behavior-and-outcomes#independent-record-outcomes"

# Reusable drafts for the correction experiments and failure gallery.
GOOD = DraftResponse(
    category="SOURCE_DATA",
    customer_reply="Records with invalid signup_date values are rejected.",
    citations=(DATE,),
)
WRONG = DraftResponse(
    category="MAPPING_CONFIGURATION",
    customer_reply=GOOD.customer_reply,
    citations=GOOD.citations,
)
BAD = DraftResponse(
    category="SOURCE_DATA",
    customer_reply="One rejected record prevents all other records from synchronizing.",
    citations=(INDEPENDENT,),
)
UNCERTAIN = DraftResponse(
    category="SOURCE_DATA",
    customer_reply="Rejected records are retried every hour.",
    citations=(DATE,),
)
MISSING = DraftResponse(
    category="SOURCE_DATA",
    customer_reply=GOOD.customer_reply,
    citations=(),
)

PASS = ClaimSupportDecision("PASS", "The passage supports rejection.")
FAIL = ClaimSupportDecision(
    "FAIL", "The passage states that records are processed independently."
)
UNKNOWN = ClaimSupportDecision(
    "INCONCLUSIVE", "The passage does not establish a retry schedule."
)

# Each case contains:
# - Case identifier
# - Initial draft
# - Scripted revision, or None when correction is unnecessary
# - Initial judge decisions
# - Judge decisions after correction
CASES = (
    ("supported", GOOD, None, [PASS], []),
    ("wrong_category", WRONG, GOOD, [], [PASS]),
    ("contradiction", BAD, GOOD, [FAIL], [PASS]),
    ("insufficient_evidence", UNCERTAIN, GOOD, [UNKNOWN], [PASS]),
    ("new_error", BAD, MISSING, [FAIL], []),
)


def compare() -> dict:
    """Compare coordinated verification with feedback-driven correction."""
    store = DataBridgeStore(ROOT / "data")
    ticket = store.load_ticket("DB-001")
    rows = []
    for case_id, draft, revision, initial_judgments, final_judgments in CASES:
        # Establish the verification result without requesting correction.
        baseline_judge = ScriptedLanguageModel(initial_judgments)
        baseline = verify_draft_with_claim_support(
            draft,
            ticket,
            store,
            baseline_judge,
            include_runtime_evidence=True,
        )

        # Prepare predetermined revisions and judgments to test correction.
        maker = ScriptedLanguageModel(
            [] if revision is None else [DraftDecision(revision)]
        )
        judge = ScriptedLanguageModel(initial_judgments + final_judgments)
        events = []

        # Run correction using the same evidence configuration as the baseline.
        result = run_feedback_correction(
            StarterHarness(SupportAgent(maker), DataBridgeTools(store)),
            ReflectedLoopState(ticket),
            draft,
            judge,
            events.append,
            instruction_version="evidence-aware",
        )

        # Preserve the original and revised verification reports for comparison.
        rows.append({
            "case_id": case_id,
            "initial_draft": asdict(draft),
            "baseline_report": asdict(baseline),
            "baseline_pass": baseline.all_checks_pass,
            "initial_report": asdict(result.initial_report),
            "final_draft": asdict(result.draft),
            "final_report": asdict(result.final_report),
            "final_pass": result.all_checks_pass,
            "revised": result.revised,
            "repair_error": result.repair_error,
            "baseline_judge_calls": len(baseline_judge.requests),
            "feedback_judge_calls": len(judge.requests),
            "maker_calls": len(maker.requests),
            "maker_requests": [asdict(request) for request in maker.requests],
            "events": events,
        })
    return {
        "experiment": "verification feedback comparison",
        "mode": "scripted, not live",
        "cases": rows,
        "baseline_passes": sum(row["baseline_pass"] for row in rows),
        "feedback_passes": sum(row["final_pass"] for row in rows),
        "revisions": sum(row["revised"] for row in rows),
        "limitation": (
            "Scripted revisions and judgments do not measure model accuracy "
            "or self-correction ability. Passing checks does not establish "
            "ticket resolution."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
