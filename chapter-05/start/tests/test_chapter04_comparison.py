"""Protect the baseline-versus-verifier comparison from regression."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from chapter04_comparison import compare


def test_db001_comparison():
    result = compare()
    assert result["baseline"]["category"] == "MAPPING_CONFIGURATION"
    assert result["baseline"]["offline_checks_passed"] == 0
    assert result["with_verification"]["category"] == "SOURCE_DATA"
    assert result["with_verification"]["category_check"] == "PASS"
    assert result["with_verification"]["verification_statuses"] == ["FAIL", "PASS"]
    assert result["with_verification"]["offline_checks_passed"] == 8
    assert result["baseline"]["model_calls"] == 4
    assert result["baseline"]["harness_steps"] == 3
    assert result["with_verification"]["model_calls"] == 5
    assert result["with_verification"]["harness_steps"] == 6
