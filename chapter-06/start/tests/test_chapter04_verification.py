"""Chapter 4: test independent category verification against trusted state."""
from pathlib import Path

import pytest

from loop_engineering.databridge import DataBridgeStore
from loop_engineering.types import DraftResponse, Ticket
from loop_engineering.verification import verify_category

DATA = Path(__file__).resolve().parents[1] / "data"


def test_rejects_chapter3_premature_mapping_diagnosis():
    store = DataBridgeStore(DATA)
    ticket = store.load_ticket("DB-001")
    draft = DraftResponse("MAPPING_CONFIGURATION", "Incorrect mapping",
                          ("sync-behavior-and-outcomes#partial-outcome",))
    result = verify_category(draft, ticket, store)
    assert result.status == "FAIL"
    assert "SOURCE_DATA" in result.finding


def test_accepts_supported_category_without_claiming_full_reply_correctness():
    store = DataBridgeStore(DATA)
    ticket = store.load_ticket("DB-001")
    draft = DraftResponse("SOURCE_DATA", "An incomplete reply", ())
    assert verify_category(draft, ticket, store).status == "PASS"


def test_missing_run_is_inconclusive():
    store = DataBridgeStore(DATA)
    ticket = Ticket("DB-X", "customer_acme", "Explain", None)
    assert verify_category(DraftResponse("SOURCE_DATA", "Text"), ticket, store).status == "INCONCLUSIVE"


def test_wrong_customer_scope_is_inconclusive():
    store = DataBridgeStore(DATA)
    ticket = Ticket("DB-X", "other_customer", "Explain", "run_001")
    assert verify_category(DraftResponse("SOURCE_DATA", "Text"), ticket, store).status == "INCONCLUSIVE"


@pytest.mark.parametrize(
    "failure_types, expected",
    [
        ([], "INCONCLUSIVE"),
        (["UNKNOWN"], "INCONCLUSIVE"),
        (["INVALID_VALUE", "MAPPING_FAILURE"], "INCONCLUSIVE"),
        (["INVALID_VALUE", "MISSING_REQUIRED_FIELD"], "PASS"),
    ],
)
def test_category_requires_one_supported_root_cause(
    monkeypatch, failure_types, expected
):
    store = DataBridgeStore(DATA)
    ticket = store.load_ticket("DB-001")
    run = {
        "customer_scope": ticket.customer_scope,
        "records": [
            {"status": "FAILED", "failure": {"type": kind}}
            for kind in failure_types
        ],
    }
    monkeypatch.setattr(store, "load_run", lambda run_id: run)
    result = verify_category(DraftResponse("SOURCE_DATA", "Text"), ticket, store)
    assert result.status == expected


@pytest.mark.parametrize("error", [FileNotFoundError, PermissionError])
def test_unavailable_run_is_inconclusive(monkeypatch, error):
    store = DataBridgeStore(DATA)
    ticket = store.load_ticket("DB-001")

    def unavailable(run_id):
        raise error("Cannot read run")

    monkeypatch.setattr(store, "load_run", unavailable)
    result = verify_category(DraftResponse("SOURCE_DATA", "Text"), ticket, store)
    assert result.status == "INCONCLUSIVE"
    assert result.finding == "Authoritative run is unavailable"
