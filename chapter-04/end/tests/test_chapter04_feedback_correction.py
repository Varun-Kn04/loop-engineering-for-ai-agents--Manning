"""Feedback-driven correction is bounded and rechecks the whole draft."""
from pathlib import Path
import json

import pytest

from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.harness import StarterHarness
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.reflection_loop import ReflectedLoopState
from loop_engineering.types import ClaimSupportDecision, DraftDecision, DraftResponse, ToolCall
from loop_engineering.verified_loop import run_feedback_correction

STORE = DataBridgeStore(Path(__file__).resolve().parents[1] / "data")
TICKET = STORE.load_ticket("DB-001")
DATE = "source-data-requirements#signup-date"
GOOD = DraftResponse("SOURCE_DATA", "Records with invalid signup_date values are rejected.", (DATE,))
BAD = DraftResponse("SOURCE_DATA", "Invalid signup_date values are accepted.", (DATE,))
UNCERTAIN = DraftResponse("SOURCE_DATA", "Rejected records are retried every hour.", (DATE,))
WRONG_CATEGORY = DraftResponse("MAPPING_CONFIGURATION", GOOD.customer_reply, GOOD.citations)
MISSING = DraftResponse("SOURCE_DATA", GOOD.customer_reply, ())
PASS = ClaimSupportDecision("PASS", "The passage supports rejection.")
FAIL = ClaimSupportDecision("FAIL", "The passage says invalid dates are rejected.")
UNKNOWN = ClaimSupportDecision("INCONCLUSIVE", "No retry schedule is established.")


def run(draft, repairs, judgments):
    maker = ScriptedLanguageModel(repairs)
    judge = ScriptedLanguageModel(judgments)
    state = ReflectedLoopState(TICKET)
    events = []
    result = run_feedback_correction(
        StarterHarness(SupportAgent(maker), DataBridgeTools(STORE)),
        state, draft, judge, events.append,
    )
    return result, maker, judge, state, events


def test_supported_draft_needs_no_repair():
    result, maker, judge, state, events = run(GOOD, [], [PASS])
    assert result.all_checks_pass and not result.revised
    assert len(judge.requests) == 1 and not maker.requests
    assert state.iteration == 0


@pytest.mark.parametrize("draft,judgments,check,status,finding", [
    (WRONG_CATEGORY, [PASS], "category", "FAIL", "expected SOURCE_DATA"),
    (MISSING, [PASS], "citations", "FAIL", "Resolution requires at least one documentation citation"),
    (BAD, [FAIL, PASS], "claim_support", "FAIL", FAIL.finding),
    (UNCERTAIN, [UNKNOWN, PASS], "claim_support", "INCONCLUSIVE", UNKNOWN.finding),
])
def test_feedback_reaches_maker_and_revised_draft_is_rechecked(
    draft, judgments, check, status, finding
):
    result, maker, judge, state, events = run(draft, [DraftDecision(GOOD)], judgments)
    assert not result.initial_report.all_checks_pass
    assert result.all_checks_pass and result.revised
    assert result.draft == GOOD
    assert len(maker.requests) == 1 and len(judge.requests) == len(judgments)
    feedback = next(e["feedback"] for e in events if e["event"] == "verification_feedback")
    assert feedback[check]["status"] == status
    assert finding in feedback[check]["finding"]
    assert json.dumps(feedback) in maker.requests[0].input_text
    assert state.iteration == 1


def test_new_error_is_detected_and_judge_is_skipped():
    result, maker, judge, state, events = run(BAD, [DraftDecision(MISSING)], [FAIL])
    assert result.revised and not result.all_checks_pass
    assert result.final_report.deterministic.citations.status == "FAIL"
    assert result.final_report.claim_support is None
    assert len(maker.requests) == len(judge.requests) == 1


def test_repair_can_request_read_only_evidence():
    result, maker, judge, state, events = run(
        UNCERTAIN,
        [ToolCall("search_documentation", {"query": "signup_date"}), DraftDecision(GOOD)],
        [UNKNOWN, PASS],
    )
    assert result.all_checks_pass
    assert len(maker.requests) == 2 and state.iteration == 2
    assert state.observations and "Prior observations:" in maker.requests[1].input_text


def test_unauthorized_action_is_rejected_by_harness():
    result, maker, judge, state, events = run(
        BAD, [ToolCall("close_ticket", {})], [FAIL],
    )
    assert not result.all_checks_pass and not result.revised
    assert "not permitted" in result.repair_error
    assert len(maker.requests) == 1


def test_failed_repair_retains_unresolved_report():
    result, maker, judge, state, events = run(BAD, [], [FAIL])
    assert not result.all_checks_pass and not result.revised
    assert result.initial_report == result.final_report
    assert result.repair_error


def test_repair_does_not_repeat_indefinitely():
    result, maker, judge, state, events = run(BAD, [DraftDecision(BAD)], [FAIL, FAIL])
    assert result.revised and not result.all_checks_pass
    assert len(maker.requests) == 1 and len(judge.requests) == 2


def test_second_evidence_request_is_not_executed():
    result, maker, judge, state, events = run(
        UNCERTAIN,
        [
            ToolCall("search_documentation", {"query": "signup_date"}),
            ToolCall("search_documentation", {"query": "retry"}),
        ],
        [UNKNOWN],
    )
    assert not result.revised
    assert not result.all_checks_pass
    assert result.draft == UNCERTAIN
    assert result.final_report == result.initial_report
    assert "demonstration limit" in result.repair_error
    assert len(state.observations) == 1
    assert state.iteration == 1
    assert len(maker.requests) == 2
    assert len(judge.requests) == 1


def test_feedback_omits_passed_checks_and_marks_skipped_judge():
    result, maker, judge, state, events = run(
        MISSING, [DraftDecision(GOOD)], [PASS]
    )
    feedback = next(
        e["feedback"] for e in events if e["event"] == "verification_feedback"
    )
    assert "category" not in feedback
    assert feedback["citations"]["status"] == "FAIL"
    assert feedback["claim_support"]["status"] == "NOT_RUN"
    assert result.all_checks_pass
