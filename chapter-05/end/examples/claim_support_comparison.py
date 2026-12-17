"""Exercise claim-support verification with scripted judgments.

Use the same nine reference cases as the live experiment. Predetermined
judgments test the workflow, not semantic accuracy.

Chapter 4, Section 4.4.3.
"""
from __future__ import annotations

import json
from pathlib import Path

from examples.claim_support_cases import CASES
from loop_engineering.citation_verification import verify_citation_existence
from loop_engineering.claim_support_verification import verify_claim_support
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.types import ClaimSupportDecision

ROOT = Path(__file__).resolve().parents[1]


def compare() -> dict:
    """Compare citation existence with scripted claim-support judgments."""
    store = DataBridgeStore(ROOT / "data")
    results = []
    for case in CASES:
        # Baseline: establish whether the required citations exist.
        baseline = verify_citation_existence(case.draft, store)

        # Supply a predetermined judgment to test the verification workflow.
        scripted = ScriptedLanguageModel([
            ClaimSupportDecision(
                case.reference,
                "Scripted reference judgment",
            )
        ])

        # Exercise the same verifier used in the live-model experiment.
        checked = verify_claim_support(case.draft, store, scripted)
        results.append({
            "case_id": case.case_id,
            "reference": case.reference,
            "reference_rationale": case.rationale,
            "citation_existence": baseline.status,
            "scripted_claim_support": checked.status,
            "model_calls": len(scripted.requests),
        })
    return {
        "experiment": "claim support comparison",
        "mode": "scripted, not live",
        "cases": results,
        "baseline_existence_passes": sum(
            r["citation_existence"] == "PASS" for r in results
        ),
        "scripted_agreements": sum(
            r["scripted_claim_support"] == r["reference"] for r in results
        ),
        "accuracy_measured": False,
        "limitation": (
            "Scripted decisions reuse reference labels. Agreement is expected "
            "by design and does not measure live-model accuracy."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
