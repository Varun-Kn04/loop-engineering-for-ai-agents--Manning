"""Keep track of a support investigation across loop iterations.

This file defines LoopState, which holds the ticket, completed
iteration count, observations collected so far, and latest result.

Unlike the naive loop, where observations stay inside a local list,
this state can be inspected by the caller after the loop returns.

The goal comes from the customer's request in the ticket. The state
does not decide whether the investigation is making progress or
whether the goal has been achieved.

For now, the state exists only in memory. It is not saved to disk
or restored after a restart.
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
