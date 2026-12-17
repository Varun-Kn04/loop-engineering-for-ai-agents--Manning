"""Check trusted evidence retrieval and customer-scope isolation."""
from pathlib import Path

from loop_engineering.claim_support_verification import verify_claim_support
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.types import ClaimSupportDecision, DraftResponse, Ticket

STORE = DataBridgeStore(Path(__file__).resolve().parents[1] / "data")
TICKET = STORE.load_ticket("DB-001")
DRAFT = DraftResponse("SOURCE_DATA", "Two records failed.", ("source-data-requirements#signup-date",))


def test_runtime_evidence_is_retrieved_from_trusted_ticket():
    judge = ScriptedLanguageModel([ClaimSupportDecision("PASS", "Supported")])
    result = verify_claim_support(DRAFT, STORE, judge, ticket=TICKET)
    assert result.status == "PASS"
    prompt = judge.requests[0].input_text
    assert "TRUSTED RUNTIME EVIDENCE" in prompt
    assert '"succeeded": 8' in prompt
    assert '"failed": 2' in prompt
    assert "r009" in prompt and "r010" in prompt
    assert "CITED PASSAGES" in prompt


def test_documentation_only_path_is_preserved():
    judge = ScriptedLanguageModel([ClaimSupportDecision("INCONCLUSIVE", "Missing runtime evidence")])
    result = verify_claim_support(DRAFT, STORE, judge)
    assert result.status == "INCONCLUSIVE"
    prompt = judge.requests[0].input_text
    assert "TRUSTED RUNTIME EVIDENCE" not in prompt
    assert "r009" not in prompt and "r010" not in prompt
    assert '"succeeded": 8' not in prompt


def test_other_customer_runtime_evidence_is_not_exposed():
    ticket = Ticket("DB-001", TICKET.customer_scope + "-other", "Why?", TICKET.sync_run_id)
    judge = ScriptedLanguageModel([])
    result = verify_claim_support(DRAFT, STORE, judge, ticket=ticket)
    assert result.status == "INCONCLUSIVE"
    assert not judge.requests


def test_missing_runtime_evidence_does_not_pass():
    ticket = Ticket("DB-001", TICKET.customer_scope, "Why?", "unknown_run")
    judge = ScriptedLanguageModel([])
    result = verify_claim_support(DRAFT, STORE, judge, ticket=ticket)
    assert result.status == "INCONCLUSIVE"
    assert not judge.requests


def test_missing_run_reference_does_not_call_judge():
    ticket = Ticket("DB-001", TICKET.customer_scope, "Why?", None)
    judge = ScriptedLanguageModel([])
    result = verify_claim_support(DRAFT, STORE, judge, ticket=ticket)
    assert result.status == "INCONCLUSIVE"
    assert result.finding == "Trusted run reference unavailable"
    assert not judge.requests
