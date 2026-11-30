"""Verify the proposed root-cause category against trusted product data.

Introduced in Chapter 4, this module defines the common verification
result and implements deterministic root-cause category verification.

The verifier reads synchronization records independently of the
producing model and compares recorded failure types with the
proposed category.

This check does not evaluate citations, customer replies, or
overall task completion.
"""
from dataclasses import dataclass
from typing import Literal

from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.types import DraftResponse, Ticket

Status = Literal["PASS", "FAIL", "INCONCLUSIVE"]


@dataclass(frozen=True)
class VerificationResult:
    """The outcome and finding of an individual verification check."""

    status: Status
    finding: str


# DataBridge domain rules mapping recorded failure types
# to support root-cause categories.
_FAILURE_CATEGORIES = {
    "INVALID_VALUE": "SOURCE_DATA",
    "MISSING_REQUIRED_FIELD": "SOURCE_DATA",
    "MAPPING_FAILURE": "MAPPING_CONFIGURATION",
    "DESTINATION_UNAVAILABLE": "DESTINATION_AVAILABILITY",
    "AUTHORIZATION_FAILURE": "AUTHORIZATION",
}


def verify_category(
    draft: DraftResponse, ticket: Ticket, store: DataBridgeStore
) -> VerificationResult:
    """Check only the root-cause category for the trusted ticket's run."""
    # Retrieve evidence using the trusted ticket's run reference.
    if not ticket.sync_run_id:
        return VerificationResult("INCONCLUSIVE", "Ticket has no trusted run reference")
    try:
        run = store.load_run(ticket.sync_run_id)
    except (ValueError, OSError, KeyError):
        return VerificationResult("INCONCLUSIVE", "Authoritative run is unavailable")
    # Ensure that the evidence belongs to the correct customer.
    if run.get("customer_scope") != ticket.customer_scope:
        return VerificationResult("INCONCLUSIVE", "Run is outside the trusted customer scope")
    failed = [r for r in run.get("records", ()) if r.get("status") == "FAILED"]
    if not failed:
        return VerificationResult("INCONCLUSIVE", "No failed records establish a root cause")
    # Establish a category only when all recorded failure types
    # are covered by the verifier's domain rules.
    types = {r.get("failure", {}).get("type") for r in failed}
    if not types <= _FAILURE_CATEGORIES.keys():
        return VerificationResult("INCONCLUSIVE", "Failure type is not covered by this check")
    categories = {_FAILURE_CATEGORIES[t] for t in types}
    if len(categories) != 1:
        return VerificationResult("INCONCLUSIVE", "Multiple root-cause categories are present")
    # Compare the proposed category with the category
    # independently established from the run evidence.
    expected = next(iter(categories))
    if draft.category != expected:
        return VerificationResult(
            "FAIL", f"Proposed category {draft.category} contradicts run evidence; expected {expected}"
        )
    return VerificationResult("PASS", "Root-cause category agrees with run evidence")
