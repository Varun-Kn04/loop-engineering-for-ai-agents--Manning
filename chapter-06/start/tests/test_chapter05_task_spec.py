"""Test task specifications and completion requirements.

Check stable IDs, immutability, reusable requirements, and invalid inputs.
Confirm that passing the existing verifier does not establish task completion.

Chapter 5, Section 5.1.
"""
from dataclasses import FrozenInstanceError

import pytest

from examples.defining_done import evaluate
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.task_spec import CompletionRequirement, TaskSpec
from loop_engineering.types import Ticket


def test_spec_uses_request_and_stable_requirement_ids():
    ticket = Ticket("DB-001", "customer_acme", "Why did only eight arrive?", "run_001")
    spec = sync_explanation_spec(ticket)
    assert spec.goal == ticket.customer_request
    assert tuple(req.requirement_id for req in spec.completion_requirements) == (
        "R1", "R2", "R3", "R4"
    )
    descriptions = " ".join(req.description for req in spec.completion_requirements)
    for answer in ("run_001", "r009", "r010", "signup_date", "SOURCE_DATA", "eight"):
        assert answer not in descriptions


def test_requirements_are_reused_for_the_same_task_type():
    first = Ticket("A", "customer_acme", "Why were records rejected?", "run_001")
    second = Ticket("B", "customer_other", "Explain the missing records.", "run_002")
    assert sync_explanation_spec(first).completion_requirements == (
        sync_explanation_spec(second).completion_requirements
    )
    assert sync_explanation_spec(first).goal != sync_explanation_spec(second).goal


def test_spec_and_nested_requirements_are_frozen():
    spec = sync_explanation_spec(Ticket("A", "customer_acme", "Explain", "run_001"))
    with pytest.raises(FrozenInstanceError):
        spec.goal = "Something else"
    with pytest.raises(FrozenInstanceError):
        spec.completion_requirements[0].description = "Skip the check"
    assert isinstance(spec.completion_requirements, tuple)


@pytest.mark.parametrize("identifier, description", [("", "Explain"), ("R1", " ")])
def test_blank_requirement_is_rejected(identifier, description):
    with pytest.raises(ValueError):
        CompletionRequirement(identifier, description)


@pytest.mark.parametrize(
    "goal, requirements",
    [
        (" ", (CompletionRequirement("R1", "Explain"),)),
        ("Explain", ()),
        ("Explain", [CompletionRequirement("R1", "Explain")]),
        ("Explain", ("Explain",)),
        ("Explain", (CompletionRequirement("R1", "One"), CompletionRequirement("R1", "Two"))),
    ],
)
def test_invalid_task_spec_is_rejected(goal, requirements):
    with pytest.raises(ValueError):
        TaskSpec(goal, requirements)


def test_sync_explanation_requires_trusted_run_reference():
    with pytest.raises(ValueError):
        sync_explanation_spec(Ticket("A", "customer_acme", "Explain"))


# Section 5.1: defining-done demonstration
def test_existing_verification_passes_incomplete_and_complete_drafts():
    result = evaluate()
    rows = result["cases"]
    assert [row["case_id"] for row in rows] == [
        "generic_statement", "incomplete_explanation", "complete_explanation"
    ]
    assert all(row["verification_pass"] for row in rows)
    assert all(row["judge_calls"] == 1 for row in rows)
    assert [row["reference_acceptable"] for row in rows] == [False, False, True]
    assert [req["requirement_id"] for req in result["task_spec"]["completion_requirements"]] == [
        "R1", "R2", "R3", "R4"
    ]
