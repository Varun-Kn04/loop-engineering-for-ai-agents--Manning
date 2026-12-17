"""Regression checks for the controlled citation comparison."""
from examples.citation_comparison import compare


def test_citation_comparison_distinguishes_resolution_from_support():
    cases = {item["case"]: item for item in compare()["cases"]}
    assert {name: item["lookup"] for name, item in cases.items()} == {
        "existing_relevant": "FOUND",
        "missing_section": "MISSING",
        "existing_irrelevant": "FOUND",
    }
    assert cases["existing_relevant"]["existence_verification"] == "PASS"
    assert cases["missing_section"]["existence_verification"] == "FAIL"
    assert cases["existing_irrelevant"]["existence_verification"] == "PASS"
    assert cases["existing_irrelevant"]["reference_support_label"] == (
        "NOT_SUPPORTED_BY_SECTION"
    )
    assert all(not item["claim_support_checked_by_runtime"] for item in cases.values())
