"""Immutable task specification and execution policies.

Combine the goal, requirements, budget, and optional futility and recovery
policies. Runtime components and changing state remain outside the contract.

Chapter 5, Sections 5.3, 5.4, and 5.5.
"""
from dataclasses import dataclass

from loop_engineering.budget import BudgetSpec
from loop_engineering.task_spec import TaskSpec
from loop_engineering.futility import FutilitySpec
from loop_engineering.failure_policy import FailurePolicy


@dataclass(frozen=True)
class LoopContract:
    """Declare the task, budget, and optional stopping and recovery policies."""

    task: TaskSpec
    budget: BudgetSpec
    futility: FutilitySpec | None = None
    failure: FailurePolicy | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.task, TaskSpec):
            raise ValueError("A valid TaskSpec is required")
        if not isinstance(self.budget, BudgetSpec):
            raise ValueError("A valid BudgetSpec is required")
        if self.futility is not None and not isinstance(self.futility, FutilitySpec):
            raise ValueError("Futility policy must be a FutilitySpec or None")
        if self.failure is not None and not isinstance(self.failure, FailurePolicy):
            raise ValueError("Failure policy must be a FailurePolicy or None")
