"""Deterministic citation resolution, including a valid but irrelevant citation."""
from pathlib import Path

import pytest

from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.types import DraftResponse
from loop_engineering.citation_verification import check_citation, check_draft_citations

DATA = Path(__file__).resolve().parents[1] / "data"


def test_existing_section_is_found():
    store = DataBridgeStore(DATA)
    result = check_citation("source-data-requirements#signup-date", store)
    assert result.status == "FOUND"


def test_unknown_document_is_missing():
    store = DataBridgeStore(DATA)
    assert check_citation("unknown-doc#signup-date", store).status == "MISSING"


def test_unknown_section_is_missing():
    store = DataBridgeStore(DATA)
    assert check_citation("source-data-requirements#unknown", store).status == "MISSING"


@pytest.mark.parametrize("citation", [
    "../secrets#section", "document", "document#", "#section", "a#b#c",
])
def test_malformed_citation_is_invalid(citation):
    store = DataBridgeStore(DATA)
    assert check_citation(citation, store).status == "INVALID"


def test_existing_but_irrelevant_citation_still_resolves():
    store = DataBridgeStore(DATA)
    # A mapping claim is not supported by a document about partial outcomes.
    # Resolution intentionally cannot decide that semantic question.
    draft = DraftResponse(
        category="MAPPING_CONFIGURATION",
        customer_reply="The field mapping is incorrect.",
        citations=("sync-behavior-and-outcomes#partial-outcome",),
    )
    checks = check_draft_citations(draft, store)
    assert len(checks) == 1
    assert checks[0].status == "FOUND"


def test_multiple_citations_are_checked_independently():
    store = DataBridgeStore(DATA)
    draft = DraftResponse(
        category="SOURCE_DATA",
        customer_reply="Two records have invalid dates.",
        citations=(
            "source-data-requirements#signup-date",
            "missing-document#section",
        ),
    )
    assert [c.status for c in check_draft_citations(draft, store)] == [
        "FOUND", "MISSING"
    ]
