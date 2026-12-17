"""Retain the changing state of a support investigation.

Observations, resource consumption, evaluation findings, and recovery
history remain available to the controller and caller. State is held
in memory and is not persisted across restarts.

Chapter 5, Sections 5.3, 5.4, and 5.5.
"""
from dataclasses import dataclass, field

from loop_engineering.budget import ResourceUsage
from loop_engineering.progress import ProgressState
from loop_engineering.recovery_state import RecoveryState
from loop_engineering.task_completion import CompletionReport
from loop_engineering.stopping import StopOutcome
from loop_engineering.types import DraftResponse, Observation, StepResult, Ticket


@dataclass
class LoopState:
    """Hold the current state of one support investigation."""

    ticket: Ticket
    # Count returned harness steps; resources.iterations_started counts cycles started.
    iteration: int = 0
    observations: list[Observation] = field(default_factory=list)
    last_result: StepResult | None = None

    # Keyword-only fields preserve positional construction in earlier examples.
    resources: ResourceUsage = field(default_factory=ResourceUsage, kw_only=True)
    latest_draft: DraftResponse | None = field(default=None, kw_only=True)
    completion: CompletionReport | None = field(default=None, kw_only=True)
    stopping: StopOutcome | None = field(default=None, kw_only=True)
    progress: ProgressState = field(default_factory=ProgressState, kw_only=True)
    recovery: RecoveryState = field(default_factory=RecoveryState, kw_only=True)

    @property
    def goal(self) -> str:
        return self.ticket.customer_request
