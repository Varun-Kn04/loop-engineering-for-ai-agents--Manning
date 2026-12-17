"""Protect the deliberately constructed verification failure examples."""

from examples.verification_failure_gallery import evaluate


def test_passing_checks_do_not_establish_reference_acceptance():
    result = evaluate()
    rows = {row["case"]: row for row in result["cases"]}

    assert set(rows) == {
        "incomplete_answer", "loss_of_useful_content", "incorrect_judge"
    }
    assert all(row["final_pass"] for row in rows.values())
    assert all(not row["reference_acceptable"] for row in rows.values())

    # Only the loss-of-content case triggers correction.
    assert {
        name: row["outcome"]["revised"] for name, row in rows.items()
    } == {
        "incomplete_answer": False,
        "loss_of_useful_content": True,
        "incorrect_judge": False,
    }
    assert rows["loss_of_useful_content"]["maker_calls"] == 1
    assert not rows["loss_of_useful_content"]["initial_pass"]
    incorrect = rows["incorrect_judge"]
    assert incorrect["initial_pass"]
    assert incorrect["maker_calls"] == 0
    assert incorrect["judge_calls"] == 1
    assert incorrect["outcome"]["draft"] == incorrect["initial_draft"]
