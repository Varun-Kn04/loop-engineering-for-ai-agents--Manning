"""Demonstrate why passing verification does not establish task completion.

Use fixed drafts and scripted judgments to isolate the existing verifier's
coverage. Offline reference assessments do not enter the verification request.

Chapter 5, Section 5.1.
"""
import json
from dataclasses import asdict
from pathlib import Path

from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.draft_verification import verify_draft_with_claim_support
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.types import ClaimSupportDecision, DraftResponse

ROOT = Path(__file__).resolve().parents[1]
DATE = "source-data-requirements#signup-date"
INDEPENDENT = "sync-behavior-and-outcomes#independent-record-outcomes"
PARTIAL = "sync-behavior-and-outcomes#partial-outcome"


def evaluate() -> dict:
    store = DataBridgeStore(ROOT / "data")
    ticket = store.load_ticket("DB-001")
    task_spec = sync_explanation_spec(ticket)

    # The last two fields of each case are offline reference assessments.
    # Neither is supplied to the verifier or the task specification.
    cases = (
        (
            "generic_statement",
            DraftResponse("SOURCE_DATA", "DataBridge processes records independently.", (INDEPENDENT,)),
            False,
            "Does not describe the run or explain the missing records.",
        ),
        (
            "incomplete_explanation",
            DraftResponse(
                "SOURCE_DATA",
                "In run_001, ten records were processed, eight succeeded, "
                "and two were rejected. The outcome was PARTIAL.",
                (PARTIAL,),
            ),
            False,
            "Accounts for the counts but does not identify the rejected records or explain why they failed.",
        ),
        (
            "complete_explanation",
            DraftResponse(
                "SOURCE_DATA",
                "In run_001, ten records were processed, eight succeeded, "
                "and two failed, resulting in a PARTIAL outcome. Records r009 "
                "and r010 were rejected because their signup_date values were "
                "invalid. This field requires a valid calendar date in YYYY-MM-DD format.",
                (PARTIAL, DATE),
            ),
            True,
            "Explains the run outcome, missing records, and cause consistently with the category and evidence.",
        ),
    )
    rows = []
    for case_id, draft, reference_acceptable, reference_reason in cases:
        # Evaluate factual support without checking completion requirements.
        judge = ScriptedLanguageModel([
            ClaimSupportDecision("PASS", "The supplied evidence supports the factual claims.")
        ])
        report = verify_draft_with_claim_support(
            draft, ticket, store, judge, include_runtime_evidence=True
        )
        rows.append({
            "case_id": case_id,
            "draft": asdict(draft),
            "verification_report": asdict(report),
            "verification_pass": report.all_checks_pass,
            "reference_acceptable": reference_acceptable,
            "reference_reason": reference_reason,
            "judge_calls": len(judge.requests),
        })
    return {
        "mode": "scripted demonstration, not live-model evaluation",
        "ticket_id": ticket.ticket_id,
        "task_spec": asdict(task_spec),
        "cases": rows,
        "limitation": "Completion requirements are declared but not enforced in Section 5.1.",
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
