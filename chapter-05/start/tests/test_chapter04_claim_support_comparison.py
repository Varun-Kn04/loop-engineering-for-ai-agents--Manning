"""Evaluation infrastructure checks, not live model performance claims."""
from examples.claim_support_cases import CASES
from examples.claim_support_comparison import compare


def test_nine_distinct_cases_with_balanced_reference_labels():
    assert len(CASES) == 9
    assert len({case.case_id for case in CASES}) == 9
    counts = {
        label: sum(c.reference == label for c in CASES)
        for label in ("PASS", "FAIL", "INCONCLUSIVE")
    }
    assert counts == {"PASS": 3, "FAIL": 3, "INCONCLUSIVE": 3}


def test_scripted_comparison_runs_without_claiming_accuracy():
    result = compare()
    assert result["mode"] == "scripted, not live"
    assert result["baseline_existence_passes"] == 9
    assert result["scripted_agreements"] == 9
    # Agreement with predetermined labels is not model accuracy.
    assert result["accuracy_measured"] is False
    assert all(c["model_calls"] == 1 for c in result["cases"])
