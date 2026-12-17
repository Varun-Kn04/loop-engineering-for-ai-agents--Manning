"""Check common verification outcomes from citation lookup results."""
from pathlib import Path

from loop_engineering.citation_verification import verify_citation_existence
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.types import DraftResponse

STORE = DataBridgeStore(Path(__file__).resolve().parents[1] / "data")


def draft(*citations: str) -> DraftResponse:
    return DraftResponse("SOURCE_DATA", "Two dates are invalid.", citations)


def test_existing_citation_passes_existence_only():
    result = verify_citation_existence(
        draft("source-data-requirements#signup-date"), STORE
    )
    assert result.status == "PASS"
    assert "claim support not checked" in result.finding


def test_missing_document_fails():
    assert verify_citation_existence(
        draft("unknown-document#section"), STORE
    ).status == "FAIL"


def test_invalid_identifier_fails():
    assert verify_citation_existence(
        draft("../unsafe#section"), STORE
    ).status == "FAIL"


def test_no_citations_fails_required_presence():
    assert verify_citation_existence(draft(), STORE).status == "FAIL"


def test_mixed_citations_fail():
    assert verify_citation_existence(
        draft("source-data-requirements#signup-date", "missing#section"), STORE
    ).status == "FAIL"


def test_existing_irrelevant_citation_does_not_establish_support():
    result = verify_citation_existence(
        DraftResponse(
            "MAPPING_CONFIGURATION",
            "The mapping is incorrect.",
            ("sync-behavior-and-outcomes#partial-outcome",),
        ),
        STORE,
    )
    assert result.status == "PASS"
    assert "claim support not checked" in result.finding


def test_missing_documentation_corpus_is_inconclusive(tmp_path):
    store = DataBridgeStore(tmp_path)
    result = verify_citation_existence(
        draft("source-data-requirements#signup-date"), store
    )
    assert result.status == "INCONCLUSIVE"
    assert result.finding == "Documentation corpus unavailable"


def test_unreadable_document_is_inconclusive(tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    docs.mkdir()
    document = docs / "source-data-requirements.md"
    document.write_text("## signup-date Signup date", encoding="utf-8")
    store = DataBridgeStore(tmp_path)

    def unavailable(*args, **kwargs):
        raise PermissionError("Cannot read document")

    monkeypatch.setattr(Path, "read_text", unavailable)
    result = verify_citation_existence(
        draft("source-data-requirements#signup-date"), store
    )
    assert result.status == "INCONCLUSIVE"


def test_invalid_document_encoding_is_inconclusive(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "source-data-requirements.md").write_bytes(b"\xff")
    result = verify_citation_existence(
        draft("source-data-requirements#signup-date"),
        DataBridgeStore(tmp_path),
    )
    assert result.status == "INCONCLUSIVE"
