"""Protect the controlled correction experiment and its measurements."""
from examples.feedback_correction_comparison import compare


def test_controlled_comparison():
    result = compare()
    assert result["baseline_passes"] == 1
    assert result["feedback_passes"] == 4
    assert result["revisions"] == 4
    rows = {row["case_id"]: row for row in result["cases"]}
    expected = {
        "supported": (True, True, 0, 1),
        "wrong_category": (False, True, 1, 1),
        "contradiction": (False, True, 1, 2),
        "insufficient_evidence": (False, True, 1, 2),
        "new_error": (False, False, 1, 1),
    }
    assert {
        name: (row["baseline_pass"], row["final_pass"],
               row["maker_calls"], row["feedback_judge_calls"])
        for name, row in rows.items()
    } == expected
    assert rows["new_error"]["final_report"]["deterministic"]["citations"]["status"] == "FAIL"
    assert rows["new_error"]["final_report"]["claim_support"] is None
    for row in rows.values():
        assert row["baseline_report"] == row["initial_report"]
