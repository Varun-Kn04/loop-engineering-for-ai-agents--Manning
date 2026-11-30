"""Test the fixed-plan architecture mismatch introduced in Chapter 3.

DB-002 shows why selecting documentation before inspecting the failed
records can leave an investigation without adequate evidence.

These tests compare reason-act and fixed planning across both failure
variants, check the resulting drafts and offline reference results,
and verify that fixture data remains unchanged.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "examples"))
from architecture_mismatch import CASES, run_one  # noqa: E402


def test_shared_first_observation_and_tool_permissions():
    results = [
        run_one(case, strategy)
        for case in ("source_data", "mapping")
        for strategy in ("reason_act", "fixed_plan")
    ]
    assert all(x["first_observation"] == results[0]["first_observation"]
               for x in results)
    assert all(x["tool_calls"] == 3 for x in results)
    assert all(x["harness_steps"] == 4 for x in results)


def test_fixed_plan_succeeds_when_source_date_guess_is_correct():
    reason = run_one("source_data", "reason_act")
    planned = run_one("source_data", "fixed_plan")
    assert reason["offline_checks_passed"] == planned["offline_checks_passed"] == 5
    assert reason["draft"] == planned["draft"]
    assert reason["model_calls"] == 4
    assert planned["model_calls"] == 2


def test_fixed_plan_misses_mapping_documentation_without_inventing_citation():
    reason = run_one("mapping", "reason_act")
    planned = run_one("mapping", "fixed_plan")
    assert reason["offline_checks_passed"] == 5
    assert planned["offline_checks_passed"] == 3
    assert reason["search_query"] == "mapping required destination field"
    assert planned["search_query"] == "date validation calendar YYYY-MM-DD"
    assert planned["draft"]["category"] == "MAPPING_CONFIGURATION"
    assert planned["draft"]["citations"] == ()
    assert "Further investigation is needed" in planned["draft"]["customer_reply"]
    assert planned["end_reason"] == "draft_returned"
    assert not planned["accepted_by_offline_reference"]


def test_example_does_not_modify_data():
    paths = sorted(p for p in CASES.rglob("*") if p.is_file())
    before = {p: p.read_bytes() for p in paths}
    for case in ("source_data", "mapping"):
        for strategy in ("reason_act", "fixed_plan"):
            run_one(case, strategy)
    assert before == {p: p.read_bytes() for p in paths}
