"""Immutable task specification and execution policies.

Combine the goal, requirements, budget, and optional futility, recovery,
approval, and escalation policies. Runtime components and changing state remain outside the contract.

Chapters 5 and 6.
"""
from dataclasses import dataclass

from loop_engineering.approval import ApprovalPolicy
from loop_engineering.escalation import EscalationPolicy
from loop_engineering.budget import BudgetSpec
from loop_engineering.task_spec import TaskSpec
from loop_engineering.futility import FutilitySpec
from loop_engineering.failure_policy import FailurePolicy


@dataclass(frozen=True)
class LoopContract:
    """Declare the task, budget, and optional execution policies."""

    task: TaskSpec
    budget: BudgetSpec
    futility: FutilitySpec | None = None
    failure: FailurePolicy | None = None

    # Human involvement is opt-in; routine read-only runs need no human response.
    approval: ApprovalPolicy | None = None
    escalation: EscalationPolicy | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.task, TaskSpec):
            raise ValueError("A valid TaskSpec is required")
        if not isinstance(self.budget, BudgetSpec):
            raise ValueError("A valid BudgetSpec is required")
        if self.futility is not None and not isinstance(self.futility, FutilitySpec):
            raise ValueError("Futility policy must be a FutilitySpec or None")
        if self.failure is not None and not isinstance(self.failure, FailurePolicy):
            raise ValueError("Failure policy must be a FailurePolicy or None")
        if self.approval is not None and not isinstance(self.approval, ApprovalPolicy):
            raise ValueError("Approval policy must be an ApprovalPolicy or None")
        if self.escalation is not None and not isinstance(self.escalation, EscalationPolicy):
            raise ValueError("Escalation policy must be an EscalationPolicy or None")
