"""Verify that DataBridge documentation citations exist.

Introduced in Chapter 4, this module performs two related tasks:
- Resolve individual citations against the documentation corpus.
- Verify that a draft satisfies the citation requirement.

Citation identifiers follow the document#section convention used
by the documentation search tool.

A successful citation lookup establishes that a section exists,
not that its content supports the customer reply.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.types import DraftResponse
from loop_engineering.verification import VerificationResult

CitationStatus = Literal["FOUND", "MISSING", "INVALID"]


@dataclass(frozen=True)
class CitationCheck:
    """The lookup result for an individual documentation citation."""

    citation: str
    status: CitationStatus
    finding: str


# Accept only document and section identifiers, not arbitrary file paths.
_SAFE_CITATION = re.compile(r"^([A-Za-z0-9_-]+)#([A-Za-z0-9_-]+)$")


def check_citation(citation: str, store: DataBridgeStore) -> CitationCheck:
    """Check an exact document and section ID against the trusted corpus."""
    match = _SAFE_CITATION.fullmatch(citation)
    if not match:
        return CitationCheck(citation, "INVALID", "Expected document#section identifier")

    document_id, section_id = match.groups()
    # Distinguish an unavailable corpus from a missing document.
    docs_root = store.data_root / "docs"
    if not docs_root.is_dir():
        raise OSError("Documentation corpus unavailable")
    path = docs_root / f"{document_id}.md"
    if not path.is_file():
        return CitationCheck(citation, "MISSING", "Documentation file not found")

    # Resolve the section identifier using the same heading
    # convention as the documentation search tool.
    text = path.read_text(encoding="utf-8")
    for section in re.split(r"(?m)^## ", text)[1:]:
        heading = section.partition("\n")[0]
        found_id = heading.split(" ", 1)[0]
        if found_id == section_id:
            return CitationCheck(citation, "FOUND", "Documentation section exists")
    return CitationCheck(citation, "MISSING", "Documentation section not found")


def check_draft_citations(
    draft: DraftResponse, store: DataBridgeStore
) -> tuple[CitationCheck, ...]:
    """Resolve every citation; do not infer whether it supports any claim."""
    return tuple(check_citation(citation, store) for citation in draft.citations)


def verify_citation_existence(
    draft: DraftResponse, store: DataBridgeStore
) -> VerificationResult:
    """Evaluate citation existence, not whether citations support claims.

    A missing or malformed citation fails the existence condition.
    The support-resolution acceptance rule requires at least one citation.
    An empty list therefore fails this check.
    """
    # An empty citation list does not satisfy the citation requirement.
    if not draft.citations:
        return VerificationResult("FAIL", "Resolution requires at least one documentation citation")
    try:
        checks = check_draft_citations(draft, store)
    except (OSError, UnicodeError):
        # Evidence-access failures prevent verification rather than
        # establish that a citation is invalid.
        return VerificationResult("INCONCLUSIVE", "Documentation corpus unavailable")
    # Every supplied citation must resolve successfully.
    problems = [check for check in checks if check.status != "FOUND"]
    if problems:
        details = "; ".join(
            f"{check.citation}: {check.status}" for check in problems
        )
        return VerificationResult("FAIL", f"Unresolved citations: {details}")
    return VerificationResult(
        "PASS", "All cited documentation sections exist; claim support not checked"
    )
