"""Test observation-driven action selection introduced in Chapter 3.

DB-002 has two variants with the same ticket and initial run summary,
but different causes of failure. The reason-act loop should use later
observations to choose the relevant documentation search.

These tests run both variants with a deterministic test model,
then compare requests, searches, citations, and unchanged fixtures.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "examples"))
from reason_act import CASES_ROOT, run_case  # noqa: E402


def test_initial_request_and_run_summary_match():
    source = run_case("source_data")
    mapping = run_case("mapping")
    assert source["model_requests"][0] == mapping["model_requests"][0]
    assert source["model_requests"][1] == mapping["model_requests"][1]
    assert source["first_observation"] == mapping["first_observation"]
    assert source["first_observation"]["data"] == {
        "run_id": "run_002", "outcome": "FAILED",
        "processed": 2, "succeeded": 0, "failed": 2,
    }


def test_observation_changes_the_documentation_search():
    source = run_case("source_data")
    mapping = run_case("mapping")
    assert "signup_date" in source["search_query"]
    assert "mapping" in mapping["search_query"]
    assert source["search_query"] != mapping["search_query"]
    assert source["draft"]["category"] == "SOURCE_DATA"
    assert mapping["draft"]["category"] == "MAPPING_CONFIGURATION"
    assert tuple(source["draft"]["citations"]) == (
        "source-data-requirements#signup-date",
    )
    assert tuple(mapping["draft"]["citations"]) == (
        "field-mapping-rules#required-mapping",
    )


def test_both_cases_use_existing_loop_and_harness():
    for name in ("source_data", "mapping"):
        result = run_case(name)
        assert result["model_calls"] == result["iterations"] == 4
        assert result["tool_calls"] == 3
        assert result["offline_category_match"]
        assert result["operations"] == [
            "inspect_sync_run", "inspect_rejected_records",
            "search_documentation", "draft_response",
        ]
        assert result["stop_reason"] == "draft_returned"
        assert all(
            record_id in result["draft"]["customer_reply"]
            for record_id in ("r201", "r202")
        )


def test_reader_fixtures_remain_unchanged():
    paths = sorted(CASES_ROOT.rglob("*"))
    files = [p for p in paths if p.is_file()]
    original = {p: p.read_bytes() for p in files}
    run_case("source_data")
    run_case("mapping")
    assert original == {p: p.read_bytes() for p in files}
