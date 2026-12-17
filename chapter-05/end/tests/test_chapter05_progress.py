"""Test evidence novelty, acceptance profiles, and futility thresholds.

Check repeated evidence, regression, oscillation, and unavailable judgments
without relying on a live model.

Chapter 5, Section 5.4.
"""
from dataclasses import FrozenInstanceError, replace

import pytest

from examples.defining_done import ROOT
from loop_engineering.acceptance_verification import AcceptanceReport
from loop_engineering.databridge.progress_evidence import evidence_identities
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.databridge.tools import DataBridgeTools
from loop_engineering.draft_verification import (
    CoordinatedVerificationReport, VerificationReport,
)
from loop_engineering.futility import FutilitySpec
from loop_engineering.progress import ProgressEvaluator, ProgressState
from loop_engineering.task_completion import CompletionReport
from loop_engineering.types import Observation, RequirementJudgment
from loop_engineering.verification import VerificationResult

STORE = DataBridgeStore(ROOT / "data")
TICKET = STORE.load_ticket("DB-001")
SPEC = sync_explanation_spec(TICKET)
IDS = tuple(r.requirement_id for r in SPEC.completion_requirements)
TOOLS = DataBridgeTools(STORE)
SCOPE = {"run_id": TICKET.sync_run_id, "customer_scope": TICKET.customer_scope}


def report(*passing, inconclusive=()):
    passed = VerificationResult("PASS", "Supported")
    judgments = tuple(
        RequirementJudgment(
            rid, "PASS" if rid in passing else
            "INCONCLUSIVE" if rid in inconclusive else "FAIL", "Finding",
        )
        for rid in IDS
    )
    return CompletionReport(
        CoordinatedVerificationReport(VerificationReport(passed, passed), passed),
        AcceptanceReport(IDS, judgments),
    )


def evaluator():
    return ProgressEvaluator(SPEC, ProgressState())


def test_repeated_evidence_and_return_to_earlier_evidence():
    progress = evaluator()
    first = evidence_identities(TICKET, TOOLS.inspect_sync_run(**SCOPE))
    second = evidence_identities(TICKET, TOOLS.inspect_rejected_records(**SCOPE))
    results = [progress.observe(evidence=e) for e in (first, first, second, first)]
    assert [r.made_progress for r in results] == [True, False, True, False]
    assert [r.consecutive_no_progress for r in results] == [0, 1, 0, 1]
    assert len(progress.state.history) == 4


def test_rejected_record_order_is_not_new_evidence():
    obs = TOOLS.inspect_rejected_records(**SCOPE)
    reordered = Observation(obs.source, {**obs.data,
        "rejected_records": list(reversed(obs.data["rejected_records"]))})
    assert evidence_identities(TICKET, obs) == evidence_identities(TICKET, reordered)


def test_unrelated_run_is_not_progress():
    obs = TOOLS.inspect_sync_run(**SCOPE)
    other = Observation(obs.source, {**obs.data, "run_id": "another_run"})
    assert evidence_identities(TICKET, other) == ()


def test_empty_search_is_not_progress():
    obs = Observation("search_documentation", {"query": "anything", "matches": []})
    assert evidence_identities(TICKET, obs) == ()


def test_documentation_novelty_ignores_search_metadata():
    first = {"citation": "doc#one", "text": "First", "score": 2}
    second = {"citation": "doc#two", "text": "Second", "score": 4}
    a = Observation("search_documentation", {"query": "one", "matches": [first, second]})
    b = Observation("search_documentation", {"query": "two", "matches": [
        {**second, "score": 1}, {**first, "score": 10},
    ]})
    assert evidence_identities(TICKET, a) == evidence_identities(TICKET, b)
    progress = evaluator()
    assert progress.observe(evidence=evidence_identities(TICKET, a)).made_progress
    assert not progress.observe(evidence=evidence_identities(TICKET, b)).made_progress
    c = Observation("search_documentation", {"query": "one", "matches": [
        {**first, "text": "Updated content"},
    ]})
    assert progress.observe(evidence=evidence_identities(TICKET, c)).made_progress


def test_evaluation_regression_oscillation_and_improvement():
    progress = evaluator()
    profiles = [("R1",), ("R1", "R2"), ("R1",), ("R1", "R2"),
                ("R1", "R2", "R3")]
    results = [progress.observe(completion=report(*p)) for p in profiles]
    assert [r.evaluation_change for r in results] == [
        "IMPROVED", "IMPROVED", "REGRESSED", "UNCHANGED", "IMPROVED",
    ]
    assert [r.consecutive_no_progress for r in results] == [0, 0, 1, 2, 0]


def test_incomparable_profiles_do_not_merge_or_replace_reference():
    progress = evaluator()
    progress.observe(completion=report("R1", "R2"))
    finding = progress.observe(completion=report("R1", "R3", "R4"))
    assert finding.evaluation_change == "INCOMPARABLE"
    assert finding.reference_profile == ("R1", "R2")
    assert not finding.made_progress
    assert progress.observe(completion=report(*IDS)).made_progress


def test_empty_profile_differs_from_unavailable_evaluation():
    progress = evaluator()
    result = progress.observe(completion=report())
    assert result.current_profile == ()
    assert result.evaluation_change == "UNCHANGED"
    unavailable = progress.observe(completion=replace(report(), acceptance=None))
    assert unavailable.current_profile is None
    assert unavailable.evaluation_change == "UNAVAILABLE"


def test_inconclusive_does_not_count_as_pass():
    progress = evaluator()
    result = progress.observe(completion=report("R1", inconclusive=("R2",)))
    assert result.reference_profile == ("R1",)
    result = progress.observe(completion=report("R1", "R2"))
    assert result.made_progress


@pytest.mark.parametrize("kind", ["missing", "error", "duplicate", "wrong_ids",
                                  "verification", "budget"])
def test_unavailable_or_invalid_evaluation_cannot_advance_reference(kind):
    candidate = report(*IDS)
    if kind == "missing":
        candidate = replace(candidate, acceptance=None)
    elif kind == "error":
        candidate = replace(candidate, acceptance=replace(candidate.acceptance, error="Unavailable"))
    elif kind == "duplicate":
        candidate = replace(candidate, acceptance=replace(
            candidate.acceptance, judgments=(candidate.acceptance.judgments[0],) * 4))
    elif kind == "wrong_ids":
        candidate = replace(candidate, acceptance=replace(candidate.acceptance, required_ids=("X",)))
    elif kind == "verification":
        candidate = replace(candidate, verification=replace(candidate.verification,
                            claim_support=VerificationResult("FAIL", "Unsupported")))
    else:
        candidate = replace(candidate, budget_denial="TIME")
    progress = evaluator()
    finding = progress.observe(completion=candidate)
    assert finding.evaluation_change == "UNAVAILABLE"
    assert not finding.made_progress
    assert finding.reference_profile == ()


def test_no_stale_evaluation_on_tool_iteration_and_independent_run_state():
    progress = evaluator()
    progress.observe(completion=report("R1"))
    finding = progress.observe(evidence=("new evidence",))
    assert finding.evaluation_change == "NOT_EVALUATED"
    assert finding.current_profile is None
    assert finding.reference_profile == ("R1",)
    other = evaluator()
    assert other.state.reference_profile == frozenset()
    assert not other.state.history
    assert not other.state.seen_evidence


@pytest.mark.parametrize("value", [0, -1, True, 1.5, None])
def test_invalid_futility_tolerance(value):
    with pytest.raises(ValueError):
        FutilitySpec(value)


def test_futility_tolerance_is_immutable_and_inclusive():
    spec = FutilitySpec(2)
    assert not spec.threshold_reached(1)
    assert spec.threshold_reached(2)
    assert spec.threshold_reached(3)
    with pytest.raises(FrozenInstanceError):
        spec.max_no_progress_iterations = 3
