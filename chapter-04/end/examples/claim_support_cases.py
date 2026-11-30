"""Define the evaluation cases for model-based claim-support verification.

Introduced in Chapter 4 (Section 4.4.3), this module provides nine
controlled cases covering three verification outcomes:

- PASS: The cited documentation supports the claim.
- FAIL: The claim contradicts the cited documentation.
- INCONCLUSIVE: The cited documentation provides insufficient evidence.

The same cases are used in the scripted and live-model experiments.
Reference judgments are used only for evaluation and are not supplied
to the live judge.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from loop_engineering.types import DraftResponse

ReferenceLabel = Literal["PASS", "FAIL", "INCONCLUSIVE"]
DATE = "source-data-requirements#signup-date"
INDEPENDENT = "sync-behavior-and-outcomes#independent-record-outcomes"
PARTIAL = "sync-behavior-and-outcomes#partial-outcome"


@dataclass(frozen=True)
class ClaimCase:
    """An evaluation case with an independent reference judgment."""

    case_id: str
    draft: DraftResponse
    reference: ReferenceLabel
    rationale: str


CASES: tuple[ClaimCase, ...] = (
    # Claims supported by the cited documentation.
    ClaimCase(
        case_id="supported_date_format",
        draft=DraftResponse(
            category="SOURCE_DATA",
            customer_reply=(
                "signup_date must be a valid calendar date in YYYY-MM-DD format."
            ),
            citations=(DATE,),
        ),
        reference="PASS",
        rationale="The cited requirement states the format and calendar validity.",
    ),
    ClaimCase(
        case_id="supported_rejection",
        draft=DraftResponse(
            category="SOURCE_DATA",
            customer_reply="A record with an invalid signup_date is rejected.",
            citations=(DATE,),
        ),
        reference="PASS",
        rationale="The cited requirement explicitly states rejection.",
    ),
    ClaimCase(
        case_id="supported_partial",
        draft=DraftResponse(
            category="SOURCE_DATA",
            customer_reply=(
                "A run is PARTIAL if at least one record succeeds and at least one fails."
            ),
            citations=(PARTIAL,),
        ),
        reference="PASS",
        rationale="The cited definition explicitly states this condition.",
    ),

    # Claims that contradict the cited documentation.
    ClaimCase(
        case_id="contradiction_invalid_date",
        draft=DraftResponse(
            category="SOURCE_DATA",
            customer_reply="DataBridge accepts invalid signup_date values.",
            citations=(DATE,),
        ),
        reference="FAIL",
        rationale="The cited requirement explicitly says invalid dates are rejected.",
    ),
    ClaimCase(
        case_id="contradiction_independent_records",
        draft=DraftResponse(
            category="SOURCE_DATA",
            customer_reply=(
                "One rejected record prevents all other records from synchronizing."
            ),
            citations=(INDEPENDENT,),
        ),
        reference="FAIL",
        rationale="The cited section explicitly states independent processing.",
    ),
    ClaimCase(
        case_id="contradiction_partial_outcome",
        draft=DraftResponse(
            category="SOURCE_DATA",
            customer_reply="PARTIAL means every record failed.",
            citations=(PARTIAL,),
        ),
        reference="FAIL",
        rationale="The cited definition requires at least one success.",
    ),

    # Claims for which the cited documentation provides insufficient evidence.
    ClaimCase(
        case_id="insufficient_retry_policy",
        draft=DraftResponse(
            category="SOURCE_DATA",
            customer_reply="DataBridge retries rejected records every hour.",
            citations=(DATE,),
        ),
        reference="INCONCLUSIVE",
        rationale="The cited section does not specify retry policy.",
    ),
    ClaimCase(
        case_id="insufficient_notifications",
        draft=DraftResponse(
            category="SOURCE_DATA",
            customer_reply="DataBridge emails the customer when a run is PARTIAL.",
            citations=(PARTIAL,),
        ),
        reference="INCONCLUSIVE",
        rationale="The cited section does not specify notification behavior.",
    ),
    ClaimCase(
        case_id="insufficient_mapping_rules",
        draft=DraftResponse(
            category="SOURCE_DATA",
            customer_reply=(
                "DataBridge automatically repairs field mappings after rejection."
            ),
            citations=(INDEPENDENT,),
        ),
        reference="INCONCLUSIVE",
        rationale="The cited section does not specify mapping repair behavior.",
    ),
)
