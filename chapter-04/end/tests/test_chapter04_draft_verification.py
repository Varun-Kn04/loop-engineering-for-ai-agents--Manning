"""A combined report must not hide partial or inconclusive results."""
from pathlib import Path

from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.draft_verification import verify_draft
from loop_engineering.types import DraftResponse, Ticket

STORE = DataBridgeStore(Path(__file__).resolve().parents[1] / "data")
TICKET = STORE.load_ticket("DB-001")
VALID_CITATION = "source-data-requirements#signup-date"


def test_both_implemented_checks_pass():
    report = verify_draft(
        DraftResponse("SOURCE_DATA", "Invalid dates.", (VALID_CITATION,)),
        TICKET, STORE,
    )
    assert report.category.status == "PASS"
    assert report.citations.status == "PASS"
    assert report.all_implemented_checks_pass


def test_correct_diagnosis_with_missing_citation_fails_requirement():
    report = verify_draft(
        DraftResponse("SOURCE_DATA", "Invalid dates.", ()),
        TICKET, STORE,
    )
    assert report.category.status == "PASS"
    assert report.citations.status == "FAIL"
    assert not report.all_implemented_checks_pass


def test_wrong_diagnosis_with_valid_citation_preserves_both_results():
    report = verify_draft(
        DraftResponse("MAPPING_CONFIGURATION", "Mapping issue.", (VALID_CITATION,)),
        TICKET, STORE,
    )
    assert report.category.status == "FAIL"
    assert report.citations.status == "PASS"
    assert not report.all_implemented_checks_pass


def test_unknown_run_is_inconclusive_not_accepted():
    ticket = Ticket("DB-001", TICKET.customer_scope, "Why?", "unknown_run")
    report = verify_draft(
        DraftResponse("SOURCE_DATA", "Invalid dates.", (VALID_CITATION,)),
        ticket, STORE,
    )
    assert report.category.status == "INCONCLUSIVE"
    assert report.citations.status == "PASS"
    assert not report.all_implemented_checks_pass


def test_existing_irrelevant_citation_passes_only_existence():
    report = verify_draft(
        DraftResponse(
            "SOURCE_DATA", "Mapping is wrong.",
            ("sync-behavior-and-outcomes#partial-outcome",),
        ),
        TICKET, STORE,
    )
    assert report.all_implemented_checks_pass
    assert "claim support not checked" in report.citations.finding


def test_unavailable_citations_do_not_hide_supported_category(monkeypatch):
    # Simulate unavailable documentation while retaining trusted run data.
    from loop_engineering.verification import VerificationResult

    monkeypatch.setattr(
        "loop_engineering.draft_verification.verify_citation_existence",
        lambda draft, store: VerificationResult(
            "INCONCLUSIVE", "Documentation corpus unavailable"
        ),
    )
    report = verify_draft(
        DraftResponse("SOURCE_DATA", "Invalid dates.", (VALID_CITATION,)),
        TICKET,
        STORE,
    )
    assert report.category.status == "PASS"
    assert report.citations.status == "INCONCLUSIVE"
    assert not report.all_implemented_checks_pass
