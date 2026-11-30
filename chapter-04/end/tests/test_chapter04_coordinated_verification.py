"""Verify ordering, explicit skipped checks, and conservative acceptance."""
from pathlib import Path

import pytest

from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.draft_verification import verify_draft_with_claim_support
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.types import ClaimSupportDecision, DraftResponse, Ticket

STORE = DataBridgeStore(Path(__file__).resolve().parents[1] / "data")
TICKET = STORE.load_ticket("DB-001")
DATE = "source-data-requirements#signup-date"
DRAFT = DraftResponse("SOURCE_DATA", "Invalid signup_date values are rejected.", (DATE,))


@pytest.mark.parametrize("status", ["PASS", "FAIL", "INCONCLUSIVE"])
def test_judge_runs_after_both_deterministic_checks_pass(status):
    judge = ScriptedLanguageModel([ClaimSupportDecision(status, "Finding")])
    report = verify_draft_with_claim_support(DRAFT, TICKET, STORE, judge)
    assert report.deterministic.all_implemented_checks_pass
    assert report.claim_support.status == status
    assert report.all_checks_pass == (status == "PASS")
    assert len(judge.requests) == 1


@pytest.mark.parametrize("draft", [
    DraftResponse("MAPPING_CONFIGURATION", "Mapping issue.", (DATE,)),
    DraftResponse("SOURCE_DATA", "Invalid dates.", ()),
])
def test_failed_deterministic_check_skips_judge(draft):
    judge = ScriptedLanguageModel([])
    report = verify_draft_with_claim_support(draft, TICKET, STORE, judge)
    assert not report.deterministic.all_implemented_checks_pass
    assert report.claim_support is None
    assert not report.all_checks_pass
    assert not judge.requests


def test_inconclusive_category_skips_judge():
    ticket = Ticket("DB-001", TICKET.customer_scope, "Why?", "unknown_run")
    judge = ScriptedLanguageModel([])
    report = verify_draft_with_claim_support(DRAFT, ticket, STORE, judge)
    assert report.deterministic.category.status == "INCONCLUSIVE"
    assert report.claim_support is None
    assert not report.all_checks_pass
    assert not judge.requests


def test_unavailable_judge_does_not_pass():
    judge = ScriptedLanguageModel([])
    report = verify_draft_with_claim_support(DRAFT, TICKET, STORE, judge)
    assert report.claim_support.status == "INCONCLUSIVE"
    assert not report.all_checks_pass


def test_inconclusive_citations_skip_judge(monkeypatch):
    from loop_engineering.verification import VerificationResult

    monkeypatch.setattr(
        "loop_engineering.draft_verification.verify_citation_existence",
        lambda draft, store: VerificationResult(
            "INCONCLUSIVE", "Documentation corpus unavailable"
        ),
    )
    judge = ScriptedLanguageModel([])
    report = verify_draft_with_claim_support(DRAFT, TICKET, STORE, judge)
    assert report.deterministic.category.status == "PASS"
    assert report.deterministic.citations.status == "INCONCLUSIVE"
    assert report.claim_support is None
    assert not report.all_checks_pass
    assert not judge.requests


def test_both_failed_checks_are_retained():
    judge = ScriptedLanguageModel([])
    draft = DraftResponse("MAPPING_CONFIGURATION", "Mapping issue.", ())
    report = verify_draft_with_claim_support(draft, TICKET, STORE, judge)
    assert report.deterministic.category.status == "FAIL"
    assert report.deterministic.citations.status == "FAIL"
    assert report.claim_support is None
    assert not report.all_checks_pass
    assert not judge.requests
