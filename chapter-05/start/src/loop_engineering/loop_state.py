"""Retain the changing state of a support investigation.

Keep observations, returned harness steps, and the latest result available
after the loop returns. State is held in memory, not persisted.

Chapter 2.
"""
from dataclasses import dataclass, field

from loop_engineering.types import Observation, StepResult, Ticket


@dataclass
class LoopState:
    """Hold the current state of one support investigation."""

    ticket: Ticket
    iteration: int = 0
    observations: list[Observation] = field(default_factory=list)
    last_result: StepResult | None = None

    @property
    def goal(self) -> str:
        return self.ticket.customer_request
