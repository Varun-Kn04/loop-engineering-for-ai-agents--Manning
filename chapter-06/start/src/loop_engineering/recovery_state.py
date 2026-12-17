"""Record model failures and recovery attempts during a run.

Retain the model role, iteration, attempt number, and recovery outcome.
A retry denied by the budget does not count as a model attempt.

Chapter 5, Section 5.5.
"""
from dataclasses import dataclass, field
from typing import Literal

from loop_engineering.budget_enforcement import BudgetReason
from loop_engineering.failure import FailureFinding

ModelRole = Literal["maker", "claim_support", "acceptance"]
RetryOutcome = Literal["RETRY", "EXHAUSTED", "NONRETRYABLE", "BUDGET_DENIED"]


@dataclass(frozen=True)
class ModelFailureEvent:
    role: ModelRole
    iteration: int
    attempt: int
    finding: FailureFinding
    outcome: RetryOutcome
    budget_reason: BudgetReason | None = None


@dataclass(frozen=True)
class RecoveryEvent:
    iteration: int
    finding: FailureFinding
    outcome: Literal["REPAIR_REQUESTED", "REPAIR_STARTED", "REPAIR_EXHAUSTED", "ABORT"]


@dataclass
class RecoveryState:
    model_failures: list[ModelFailureEvent] = field(default_factory=list)
    retries_started: int = 0
    repairs_started: int = 0
    events: list[RecoveryEvent] = field(default_factory=list)
