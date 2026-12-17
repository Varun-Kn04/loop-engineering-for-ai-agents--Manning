"""Controlled tests of scoped model-based verification, not model accuracy."""
from pathlib import Path

import pytest

from loop_engineering.claim_support_verification import verify_claim_support
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.types import ClaimSupportDecision, DraftResponse, DraftDecision

STORE = DataBridgeStore(Path(__file__).resolve().parents[1] / "data")
CITATION = "source-data-requirements#signup-date"


@pytest.mark.parametrize(
    ("reply", "judgment", "expected"),
    [
        ("signup_date must be YYYY-MM-DD.", ClaimSupportDecision("PASS", "Supported by requirement"), "PASS"),
        (
            "DataBridge accepts invalid signup_date values.",
            ClaimSupportDecision("FAIL", "The cited requirement states that invalid dates are rejected."),
            "FAIL",
        ),
        ("A downstream system may be unavailable.", ClaimSupportDecision("INCONCLUSIVE", "No downstream evidence"), "INCONCLUSIVE"),
    ],
)
def test_scripted_claim_judgment_receives_actual_evidence(reply, judgment, expected):
    model = ScriptedLanguageModel([judgment])
    result = verify_claim_support(DraftResponse("SOURCE_DATA", reply, (CITATION,)), STORE, model)
    assert result.status == expected
    assert len(model.requests) == 1
    request = model.requests[0]
    assert reply in request.input_text
    assert "signup_date" in request.input_text
    assert "YYYY-MM-DD" in request.input_text
    assert "golden" not in request.input_text.lower()


def test_missing_citation_does_not_call_model():
    model = ScriptedLanguageModel([])
    result = verify_claim_support(DraftResponse("SOURCE_DATA", "Invalid dates.", ()), STORE, model)
    assert result.status == "FAIL"
    assert not model.requests


def test_unresolved_citation_does_not_call_model():
    model = ScriptedLanguageModel([])
    result = verify_claim_support(
        DraftResponse("SOURCE_DATA", "Invalid dates.", ("source-data-requirements#missing",)),
        STORE, model,
    )
    assert result.status == "INCONCLUSIVE"
    assert not model.requests


def test_unexpected_model_decision_is_inconclusive():
    model = ScriptedLanguageModel([DraftDecision(DraftResponse("SOURCE_DATA", "ok"))])
    result = verify_claim_support(DraftResponse("SOURCE_DATA", "Invalid dates.", (CITATION,)), STORE, model)
    assert result.status == "INCONCLUSIVE"


def test_model_exhaustion_is_inconclusive():
    model = ScriptedLanguageModel([])
    result = verify_claim_support(DraftResponse("SOURCE_DATA", "Invalid dates.", (CITATION,)), STORE, model)
    assert result.status == "INCONCLUSIVE"


@pytest.mark.parametrize("reply", ["", "   "])
def test_empty_reply_fails_without_model_call(reply):
    model = ScriptedLanguageModel([])
    result = verify_claim_support(
        DraftResponse("SOURCE_DATA", reply, (CITATION,)), STORE, model
    )
    assert result.status == "FAIL"
    assert not model.requests


@pytest.mark.parametrize("decision", [
    ClaimSupportDecision("UNKNOWN", "Finding"),
    ClaimSupportDecision("PASS", ""),
    ClaimSupportDecision("PASS", "   "),
    ClaimSupportDecision("PASS", None),
])
def test_invalid_judgment_is_inconclusive(decision):
    # Deliberately violate the decision contract to exercise validation.
    model = ScriptedLanguageModel([decision])
    result = verify_claim_support(
        DraftResponse("SOURCE_DATA", "Invalid dates.", (CITATION,)),
        STORE,
        model,
    )
    assert result.status == "INCONCLUSIVE"
    assert result.finding == "Checker returned an invalid judgment"


def test_unavailable_cited_evidence_does_not_call_model(tmp_path):
    model = ScriptedLanguageModel([])
    result = verify_claim_support(
        DraftResponse("SOURCE_DATA", "Invalid dates.", (CITATION,)),
        DataBridgeStore(tmp_path),
        model,
    )
    assert result.status == "INCONCLUSIVE"
    assert not model.requests
