"""Compare citation existence with claim support.

Introduced in Chapter 4 (Section 4.3.3), this experiment examines
three citation scenarios:

- An existing citation that supports the claim.
- A reference to a nonexistent documentation section.
- An existing citation that does not support the claim.

The runtime verifier checks citation existence using deterministic
code. Reference judgments about claim support are defined separately
for evaluation and do not influence the verification result.

No language model is used in this experiment.
"""
from __future__ import annotations

import json
from pathlib import Path

from loop_engineering.citation_verification import (
    check_draft_citations,
    verify_citation_existence,
)
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.types import DraftResponse

ROOT = Path(__file__).resolve().parents[1]

# Each case contains an identifier, a draft response,
# and an independently defined reference-support label.
CASES = (
    (
        "existing_relevant",
        DraftResponse(
            "SOURCE_DATA",
            "An invalid signup_date causes a record to be rejected.",
            ("source-data-requirements#signup-date",),
        ),
        "SUPPORTED_BY_SECTION",
    ),
    (
        "missing_section",
        DraftResponse(
            "SOURCE_DATA",
            "An invalid signup_date causes a record to be rejected.",
            ("source-data-requirements#not-a-section",),
        ),
        "NO_SECTION",
    ),
    (
        "existing_irrelevant",
        DraftResponse(
            "MAPPING_CONFIGURATION",
            "The field mapping is incorrect.",
            ("sync-behavior-and-outcomes#partial-outcome",),
        ),
        "NOT_SUPPORTED_BY_SECTION",
    ),
)


def compare() -> dict:
    """Compare citation lookup and verification with reference judgments."""
    store = DataBridgeStore(ROOT / "data")
    cases = []
    for case_id, draft, reference_support in CASES:
        # Resolve individual citation identifiers.
        checks = check_draft_citations(draft, store)

        # Evaluate whether the draft satisfies the citation requirement.
        result = verify_citation_existence(draft, store)
        cases.append({
            "case": case_id,
            "citation": draft.citations[0],
            "lookup": checks[0].status,
            "existence_verification": result.status,
            "reference_support_label": reference_support,
            "claim_support_checked_by_runtime": False,
        })
    return {
        "experiment": "citation existence versus claim support",
        "model": "none (deterministic code)",
        "cases": cases,
        "limitation": (
            "Reference support labels are author-specified, not model "
            "or deterministic verifier outputs."
        ),
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
