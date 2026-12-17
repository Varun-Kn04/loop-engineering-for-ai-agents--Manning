"""Represent the outcome of a completed loop execution.

Record why execution ended without discarding the work retained
in loop state. The controller determines the terminal state.

Chapter 5, Sections 5.3 and 5.4.
"""
from dataclasses import dataclass
from typing import Literal

from loop_engineering.budget_enforcement import BudgetReason

TerminalState = Literal["SUCCESS", "BUDGET_EXHAUSTED", "FAILED", "FUTILITY"]


@dataclass(frozen=True)
class StopOutcome:
    """A terminal state and its diagnostic reason, separate from work."""

    terminal_state: TerminalState
    reason: str
    # A denied operation and an observed overrun are different facts.
    budget_reason: BudgetReason | None = None
    budget_overruns: tuple[BudgetReason, ...] = ()
