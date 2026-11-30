"""Combine and coordinate verification checks for a support draft.

Introduced in Chapter 4, this module performs two related tasks:
- Combine deterministic category and citation-existence checks.
- Coordinate deterministic and model-based claim-support checks.

Deterministic checks run first. Model-based verification runs only
when both deterministic checks pass.

The reports preserve individual verification findings without
deciding whether the overall support task is complete.
"""
from __future__ import annotations

from dataclasses import dataclass

from loop_engineering.citation_verification import verify_citation_existence
from loop_engineering.claim_support_verification import verify_claim_support
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.llm.base import LanguageModel
from loop_engineering.types import DraftResponse, Ticket
from loop_engineering.verification import VerificationResult, verify_category


@dataclass(frozen=True)
class VerificationReport:
    """Combined results of the deterministic verification checks."""

    category: VerificationResult
    citations: VerificationResult

    @property
    def all_implemented_checks_pass(self) -> bool:
        """Return True only when both deterministic checks pass."""
        return self.category.status == "PASS" and self.citations.status == "PASS"


def verify_draft(
    draft: DraftResponse, ticket: Ticket, store: DataBridgeStore
) -> VerificationReport:
    """Evaluate diagnosis and citation requirements independently."""
    return VerificationReport(
        category=verify_category(draft, ticket, store),
        citations=verify_citation_existence(draft, store),
    )


@dataclass(frozen=True)
class CoordinatedVerificationReport:
    """Combined deterministic and model-based verification results.

    A claim_support value of None indicates that the model-based
    check was not executed.
    """
    deterministic: VerificationReport
    claim_support: VerificationResult | None

    @property
    def all_checks_pass(self) -> bool:
        """Return True only when all three verification checks pass."""
        return (
            self.deterministic.all_implemented_checks_pass
            and self.claim_support is not None
            and self.claim_support.status == "PASS"
        )


def verify_draft_with_claim_support(
    draft: DraftResponse,
    ticket: Ticket,
    store: DataBridgeStore,
    judge: LanguageModel,
    *, include_runtime_evidence: bool = False,
) -> CoordinatedVerificationReport:
    """Coordinate deterministic and model-based verification.

    Runtime evidence is optional to support the documentation-only
    and evidence-aware experiments developed in Chapter 4.
    """
    # Run both deterministic checks and retain their findings.
    deterministic = verify_draft(draft, ticket, store)

    # None represents a check that has not been executed.
    claim_support = None

    # Invoke the judge only when both deterministic checks pass.
    if deterministic.all_implemented_checks_pass:
        claim_support = verify_claim_support(
            draft,
            store,
            judge,
            ticket=ticket if include_runtime_evidence else None,
        )

    return CoordinatedVerificationReport(
        deterministic, claim_support
    )
