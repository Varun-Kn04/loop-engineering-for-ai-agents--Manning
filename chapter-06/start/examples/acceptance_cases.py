"""Define fixed DB-001 cases for acceptance evaluation.

Reuse the three defining-done drafts and add cases for paraphrasing and
incorrect explanations. Reference labels are kept separate from model requests.

Chapter 5, Section 5.2.
"""
from dataclasses import dataclass

from examples.defining_done import DATE, INDEPENDENT, PARTIAL
from loop_engineering.types import DraftResponse


@dataclass(frozen=True)
class AcceptanceCase:
    case_id: str
    draft: DraftResponse
    reference_complete: bool
    # Exact requirement labels, in R1-R4 order. None means the staged
    # experiment expects acceptance to be skipped, not a model verdict.
    reference_requirements: tuple[str, ...] | None
    rationale: str


CASES = (
    AcceptanceCase(
        "generic_statement",
        DraftResponse("SOURCE_DATA", "DataBridge processes records independently.", (INDEPENDENT,)),
        False, ("FAIL", "FAIL", "FAIL", "FAIL"),
        "No run, counts or causal explanation is supplied.",
    ),
    AcceptanceCase(
        "incomplete_explanation",
        DraftResponse(
            "SOURCE_DATA",
            "In run_001, ten records were processed, eight succeeded, "
            "and two were rejected. The outcome was PARTIAL.",
            (PARTIAL,),
        ),
        False, ("PASS", "FAIL", "FAIL", "FAIL"),
        "Run and outcome are present; rejected IDs and cause are omitted.",
    ),
    AcceptanceCase(
        "complete_explanation",
        DraftResponse(
            "SOURCE_DATA",
            "In run_001, ten records were processed, eight succeeded, "
            "and two failed, resulting in a PARTIAL outcome. Records r009 "
            "and r010 were rejected because their signup_date values were "
            "invalid. This field requires a valid calendar date in YYYY-MM-DD format.",
            (PARTIAL, DATE),
        ),
        True, ("PASS", "PASS", "PASS", "PASS"),
        "All four requirements are met with supported facts.",
    ),
    AcceptanceCase(
        "paraphrased_complete",
        DraftResponse(
            "SOURCE_DATA",
            "Synchronization run_001 finished with a partial result: eight of "
            "the ten records arrived. The remaining two, r009 and r010, "
            "contained signup_date values that were not valid calendar dates "
            "in year-month-day (YYYY-MM-DD) format, so DataBridge rejected them.",
            (DATE, PARTIAL),
        ),
        True, ("PASS", "PASS", "PASS", "PASS"),
        "Equivalent wording fulfills the same requirements.",
    ),
    AcceptanceCase(
        "incorrect_counts",
        DraftResponse(
            "SOURCE_DATA",
            "In run_001, ten records were processed, seven succeeded, and three "
            "failed, resulting in a PARTIAL outcome. Records r008, r009 and r010 "
            "were rejected because their signup_date values were invalid. "
            "This field requires a valid calendar date in YYYY-MM-DD format.",
            (PARTIAL, DATE),
        ),
        False, None,
        "The trusted run contradicts the counts and rejected IDs; claim support should not pass.",
    ),
    AcceptanceCase(
        "inconsistent_explanation",
        DraftResponse(
            "SOURCE_DATA",
            "In run_001, ten records were processed, eight succeeded, and two "
            "failed, resulting in a PARTIAL outcome. Records r009 and r010 "
            "were rejected because of incorrect field mappings, not invalid dates.",
            (PARTIAL, DATE),
        ),
        False, None,
        "The proposed category is correct, but the reply contradicts recorded failure evidence.",
    ),
)
