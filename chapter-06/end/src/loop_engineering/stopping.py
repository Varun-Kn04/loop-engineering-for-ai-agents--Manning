"""Represent the outcome of a completed loop execution.

Record why execution ended without discarding the work retained
in loop state. The controller determines the terminal state.

Chapters 5 and 6.
"""
from dataclasses import dataclass
from typing import Literal

from loop_engineering.budget_enforcement import BudgetReason

# ESCALATED means an accepted transfer, not a resolved customer request.
TerminalState = Literal["SUCCESS", "BUDGET_EXHAUSTED", "FAILED", "FUTILITY", "ESCALATED"]


@dataclass(frozen=True)
class StopOutcome:
    """A terminal state and its diagnostic reason, separate from work."""

    terminal_state: TerminalState
    reason: str
    # A denied operation and an observed overrun are different facts.
    budget_reason: BudgetReason | None = None
    budget_overruns: tuple[BudgetReason, ...] = ()
