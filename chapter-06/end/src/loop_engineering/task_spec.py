"""Declare the goal and completion requirements for a task.

Stable requirement IDs connect the specification to acceptance checks.
The specification remains separate from the changing execution state.

Chapter 5, Section 5.1.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class CompletionRequirement:
    requirement_id: str
    description: str

    def __post_init__(self) -> None:
        if not isinstance(self.requirement_id, str) or not self.requirement_id.strip():
            raise ValueError("Requirement identifier must be nonempty")
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("Requirement description must be nonempty")


@dataclass(frozen=True)
class TaskSpec:
    goal: str
    completion_requirements: tuple[CompletionRequirement, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.goal, str) or not self.goal.strip():
            raise ValueError("Goal must be nonempty")
        if not isinstance(self.completion_requirements, tuple):
            raise ValueError("Completion requirements must be an immutable tuple")
        if not self.completion_requirements or not all(
            isinstance(req, CompletionRequirement)
            for req in self.completion_requirements
        ):
            raise ValueError("At least one valid completion requirement is required")
        ids = [req.requirement_id for req in self.completion_requirements]
        if len(ids) != len(set(ids)):
            raise ValueError("Completion requirement identifiers must be unique")
