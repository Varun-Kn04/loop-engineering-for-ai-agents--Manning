"""Test acceptance judgments and staged completion.

Use scripted models and fake provider responses to check requirement coverage,
evidence handling, and experiment accounting without live API calls.

Chapter 5, Section 5.2.
"""
import json
from types import SimpleNamespace

import pytest

from examples.acceptance_cases import CASES
from examples.acceptance_comparison import compare
from examples.acceptance_live import evaluate
from examples.defining_done import ROOT, DATE, evaluate as defining_done
from loop_engineering.acceptance_verification import validate_acceptance, verify_acceptance
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.llm.base import ModelError
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.llm.openai_acceptance import OpenAIAcceptanceModel
from loop_engineering.task_completion import evaluate_completion
from loop_engineering.types import (
    AcceptanceDecision, ClaimSupportDecision, DraftDecision, DraftResponse,
    ModelRequest, RequirementJudgment, Ticket,
)

STORE = DataBridgeStore(ROOT / "data")
TICKET = STORE.load_ticket("DB-001")
SPEC = sync_explanation_spec(TICKET)
DRAFT = DraftResponse("SOURCE_DATA", "Records with invalid signup_date values are rejected.", (DATE,))
PASSES = tuple(RequirementJudgment(r.requirement_id, "PASS", "Satisfied") for r in SPEC.completion_requirements)


# Section 5.2: acceptance judgment validation and evidence


def test_valid_judgments_are_ordered_by_specification():
    report = validate_acceptance(SPEC, AcceptanceDecision(tuple(reversed(PASSES))))
    assert report.all_requirements_pass
    assert report.judgments == PASSES


@pytest.mark.parametrize("decision", [
    AcceptanceDecision(()),
    AcceptanceDecision(PASSES[:-1]),
    AcceptanceDecision(PASSES + (PASSES[0],)),
    AcceptanceDecision(PASSES[:-1] + (RequirementJudgment("UNKNOWN", "PASS", "Yes"),)),
    AcceptanceDecision(PASSES[:-1] + (RequirementJudgment("R4", "DONE", "Yes"),)),
    AcceptanceDecision(PASSES[:-1] + (RequirementJudgment("R4", "PASS", " "),)),
    AcceptanceDecision(PASSES[:-1] + (RequirementJudgment("R4", "PASS", None),)),
    AcceptanceDecision(list(PASSES)),
    AcceptanceDecision(("not a judgment",)),
    DraftDecision(DRAFT),
])
def test_malformed_decision_cannot_pass(decision):
    report = validate_acceptance(SPEC, decision)
    assert not report.all_requirements_pass
    assert report.error
    assert report.judgments == ()


@pytest.mark.parametrize("status", ["FAIL", "INCONCLUSIVE"])
def test_valid_nonpassing_judgment_is_preserved(status):
    report = validate_acceptance(SPEC, AcceptanceDecision(
        PASSES[:-1] + (RequirementJudgment("R4", status, "Unresolved"),)
    ))
    assert report.error is None
    assert report.judgments[-1].status == status
    assert not report.all_requirements_pass


def test_checker_receives_authoritative_requirements_and_scoped_evidence():
    judge = ScriptedLanguageModel([AcceptanceDecision(PASSES)])
    report = verify_acceptance(SPEC, DRAFT, TICKET, STORE, judge)
    assert report.all_requirements_pass
    assert len(judge.requests) == 1
    data = json.loads(judge.requests[0].input_text)
    assert data["task_spec"]["goal"] == TICKET.customer_request
    assert [r["requirement_id"] for r in data["task_spec"]["completion_requirements"]] == ["R1", "R2", "R3", "R4"]
    assert data["trusted_evidence"]["sync_run"]["succeeded"] == 8
    assert len(data["trusted_evidence"]["rejected_records"]["rejected_records"]) == 2
    assert data["trusted_evidence"]["cited_documentation"][0]["citation"] == DATE
    assert "reference_acceptable" not in data


def test_checker_failure_is_not_success():
    report = verify_acceptance(SPEC, DRAFT, TICKET, STORE, ScriptedLanguageModel([]))
    assert report.error
    assert not report.all_requirements_pass


@pytest.mark.parametrize("ticket", [
    Ticket("DB-001", "other_customer", TICKET.customer_request, "run_001"),
    Ticket("DB-001", TICKET.customer_scope, TICKET.customer_request, "missing_run"),
    Ticket("DB-001", TICKET.customer_scope, "Different goal", "run_001"),
])
def test_unavailable_or_mismatched_evidence_prevents_model_call(ticket):
    judge = ScriptedLanguageModel([AcceptanceDecision(PASSES)])
    report = verify_acceptance(SPEC, DRAFT, ticket, STORE, judge)
    assert report.error
    assert not report.all_requirements_pass
    assert judge.requests == []


def test_missing_citation_evidence_prevents_model_call():
    judge = ScriptedLanguageModel([AcceptanceDecision(PASSES)])
    draft = DraftResponse("SOURCE_DATA", "A reply", ("missing#section",))
    report = verify_acceptance(SPEC, draft, TICKET, STORE, judge)
    assert report.error
    assert not report.all_requirements_pass
    assert judge.requests == []


# Section 5.2: staged task completion


def test_three_draft_comparison():
    rows = compare()["cases"]
    assert [r["verification_pass"] for r in rows] == [True, True, True]
    assert [r["complete"] for r in rows] == [False, False, True]
    assert [r["complete"] for r in rows] == [r["reference_acceptable"] for r in rows]
    assert all(r["acceptance_judge_calls"] == 1 for r in rows)


@pytest.mark.parametrize("draft", [
    DraftResponse("MAPPING_CONFIGURATION", DRAFT.customer_reply, DRAFT.citations),
    DraftResponse("SOURCE_DATA", DRAFT.customer_reply, ()),
])
def test_deterministic_failure_skips_both_model_checks(draft):
    claim = ScriptedLanguageModel([])
    acceptance = ScriptedLanguageModel([])
    result = evaluate_completion(SPEC, draft, TICKET, STORE, claim, acceptance)
    assert not result.complete
    assert result.acceptance is None
    assert claim.requests == acceptance.requests == []


@pytest.mark.parametrize("status", ["FAIL", "INCONCLUSIVE"])
def test_claim_support_nonpass_skips_acceptance(status):
    claim = ScriptedLanguageModel([ClaimSupportDecision(status, "Not established")])
    acceptance = ScriptedLanguageModel([AcceptanceDecision(PASSES)])
    result = evaluate_completion(SPEC, DRAFT, TICKET, STORE, claim, acceptance)
    assert not result.complete
    assert result.acceptance is None
    assert len(claim.requests) == 1
    assert acceptance.requests == []


def test_complete_looking_incorrect_reply_cannot_pass_when_claim_checker_rejects():
    draft = DraftResponse(
        "SOURCE_DATA",
        "In run_001, all ten records succeeded. Records r009 and r010 had invalid dates.",
        (DATE,),
    )
    claim = ScriptedLanguageModel([ClaimSupportDecision("FAIL", "Contradicts recorded counts")])
    acceptance = ScriptedLanguageModel([AcceptanceDecision(PASSES)])
    result = evaluate_completion(SPEC, draft, TICKET, STORE, claim, acceptance)
    assert not result.complete
    assert result.acceptance is None
    assert acceptance.requests == []


@pytest.mark.parametrize("decisions", [
    [],
    [AcceptanceDecision(PASSES[:-1])],
    [AcceptanceDecision(PASSES + (PASSES[0],))],
    [AcceptanceDecision(PASSES[:-1] + (RequirementJudgment("R4", "INCONCLUSIVE", "Unclear"),))],
])
def test_nonpassing_acceptance_prevents_completion(decisions):
    claim = ScriptedLanguageModel([ClaimSupportDecision("PASS", "Supported")])
    acceptance = ScriptedLanguageModel(decisions)
    result = evaluate_completion(SPEC, DRAFT, TICKET, STORE, claim, acceptance)
    assert result.verification.all_checks_pass
    assert result.acceptance is not None
    assert not result.complete


# Section 5.2: live experiment accounting and adapter tests (offline)


class RecordedModel(ScriptedLanguageModel):
    model = "scripted"

    def decide(self, request):
        self.last_usage = {"input_tokens": 10, "output_tokens": 2}
        return super().decide(request)


def acceptance_decisions():
    return [
        AcceptanceDecision(tuple(
            RequirementJudgment(f"R{i}", status, "Scripted finding")
            for i, status in enumerate(case.reference_requirements, 1)
        ))
        for case in CASES if case.reference_requirements is not None
    ]


def claim_decisions():
    return [
        ClaimSupportDecision("PASS" if i < 4 else "FAIL", "Scripted finding")
        for i in range(6)
    ]


def test_first_three_drafts_match_defining_done():
    from dataclasses import asdict
    assert [asdict(c.draft) for c in CASES[:3]] == [
        row["draft"] for row in defining_done()["cases"]
    ]


def test_live_runner_measures_staged_comparison():
    claim = RecordedModel(claim_decisions())
    acceptance = RecordedModel(acceptance_decisions())
    result = evaluate(claim, acceptance)
    assert result["experiment_complete"]
    assert result["task_correct"] == result["scored_cases"] == 6
    assert result["baseline_correct"] == 4
    assert result["baseline_false_completion"] == 2
    assert result["false_completion"] == result["false_rejection"] == 0
    assert result["requirement_correct"] == result["requirement_scored"] == 16
    assert result["acceptance_skipped"] == 2
    assert result["claim_model_calls"] == 6
    assert result["acceptance_model_calls"] == 4
    assert result["total_input_tokens"] == 100
    assert result["total_output_tokens"] == 20
    for request in acceptance.requests:
        data = json.loads(request.input_text)
        assert set(data) == {"task_spec", "draft", "trusted_evidence"}


def test_failed_claim_request_is_not_scored_as_correct_rejection():
    result = evaluate(RecordedModel([]), RecordedModel([]))
    assert not result["experiment_complete"]
    assert result["scored_cases"] == 0
    assert result["cases"][0]["execution_error"]
    assert result["cases"][0]["correct"] is None
    assert result["claim_model_calls"] == 1
    assert result["acceptance_model_calls"] == 0


def test_invalid_acceptance_is_not_scored_as_correct_rejection():
    result = evaluate(RecordedModel(claim_decisions()), RecordedModel([AcceptanceDecision(())]))
    assert result["scored_cases"] == 0
    assert result["cases"][0]["execution_error"]
    assert result["requirement_scored"] == 0


def test_skipped_positive_case_counts_as_false_rejection():
    claim = claim_decisions()
    claim[2] = ClaimSupportDecision("INCONCLUSIVE", "Insufficient evidence")
    decisions = acceptance_decisions()
    del decisions[2]
    result = evaluate(RecordedModel(claim), RecordedModel(decisions))
    assert result["experiment_complete"]
    assert result["false_rejection"] == 1
    assert result["requirement_scored"] == 12


def test_missing_usage_is_not_zero():
    result = evaluate(ScriptedLanguageModel(claim_decisions()), ScriptedLanguageModel(acceptance_decisions()))
    assert result["total_input_tokens"] is None


def test_adapter_translates_structured_output_without_sdk():
    captured = {}
    def create(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            output_text=json.dumps({"judgments": [
                {"requirement_id": "R1", "status": "PASS", "finding": "Present"}
            ]}),
            usage=SimpleNamespace(input_tokens=10, output_tokens=2, total_tokens=12),
        )

    # Bypass provider initialization: no SDK or credentials required.
    adapter = OpenAIAcceptanceModel.__new__(OpenAIAcceptanceModel)
    adapter.model = "scripted"
    adapter._client = SimpleNamespace(responses=SimpleNamespace(create=create))
    decision = adapter.decide(ModelRequest("Check", "Evidence"))
    assert decision == AcceptanceDecision((RequirementJudgment("R1", "PASS", "Present"),))
    assert captured["text"]["format"]["strict"] is True
    assert adapter.last_usage["total_tokens"] == 12


@pytest.mark.parametrize("payload", ["not JSON", '{"judgments": {}}', '{"judgments": [{}]}'])
def test_adapter_rejects_malformed_payload(payload):
    adapter = OpenAIAcceptanceModel.__new__(OpenAIAcceptanceModel)
    adapter.model = "scripted"
    adapter._client = SimpleNamespace(responses=SimpleNamespace(
        create=lambda **kwargs: SimpleNamespace(output_text=payload, usage=None)
    ))
    with pytest.raises(ModelError):
        adapter.decide(ModelRequest("Check", "Evidence"))
