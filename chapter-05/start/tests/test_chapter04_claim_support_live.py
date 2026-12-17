"""Test evaluation accounting without making live model requests."""

import pytest

from examples.claim_support_cases import CASES
from examples.claim_support_live import evaluate
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.types import ClaimSupportDecision


class RecordedScriptedModel(ScriptedLanguageModel):
    """Supply predictable judgments and simulated per-request usage."""

    model = "scripted"

    def __init__(self, decisions):
        super().__init__(decisions)
        self.last_usage = {}

    def decide(self, request):
        self.last_usage = {"input_tokens": 10, "output_tokens": 2}
        return super().decide(request)


def decisions_for(cases):
    return [
        ClaimSupportDecision(case.reference, case.rationale)
        for case in cases
    ]


def test_complete_run_counts_valid_inconclusive_judgments():
    model = RecordedScriptedModel(decisions_for(CASES))
    report = evaluate(model)
    assert report["complete"]
    assert report["execution_error"] is None
    assert report["correct"] == report["total"] == 9
    assert report["total_input_tokens"] == 90
    assert report["total_output_tokens"] == 18


@pytest.mark.parametrize("completed", [0, 6, 8])
def test_failed_request_is_excluded_from_accuracy(completed):
    # Exhaust the scripted decisions to simulate an unavailable judgment.
    # Cases 7 and 9 expect INCONCLUSIVE, but a failure is not a judgment.
    model = RecordedScriptedModel(decisions_for(CASES[:completed]))
    report = evaluate(model)
    assert not report["complete"]
    assert report["correct"] == report["total"] == completed
    assert len(report["cases"]) == completed
    assert report["execution_error"]["case_id"] == CASES[completed].case_id
    assert report["execution_error"]["reason"] == "Model-based check unavailable"
    assert report["total_input_tokens"] == 10 * (completed + 1)
    assert report["total_output_tokens"] == 2 * (completed + 1)
