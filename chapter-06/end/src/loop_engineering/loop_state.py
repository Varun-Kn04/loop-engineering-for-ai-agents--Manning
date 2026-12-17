"""Retain the changing state of a support investigation.

Observations, resource consumption, evaluation findings, recovery history,
and human interaction records remain available to the controller and caller. State is held
in memory and is not persisted across restarts.

Chapters 5 and 6.
"""
from dataclasses import dataclass, field

from loop_engineering.approval import ApprovalRequest, ApprovalResponse
from loop_engineering.escalation import (
    ClarificationRequest, ClarificationResponse, HandoffRequest, HandoffResponse,
)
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

    # Retain requests even when no human response is available.
    approval_requests: list[ApprovalRequest] = field(default_factory=list, kw_only=True)
    approval_responses: list[ApprovalResponse] = field(default_factory=list, kw_only=True)

    # Keep human assistance separate from approval; neither implies completion.
    clarification_requests: list[ClarificationRequest] = field(default_factory=list, kw_only=True)
    clarification_responses: list[ClarificationResponse] = field(default_factory=list, kw_only=True)
    handoff_requests: list[HandoffRequest] = field(default_factory=list, kw_only=True)
    handoff_responses: list[HandoffResponse] = field(default_factory=list, kw_only=True)

    @property
    def goal(self) -> str:
        return self.ticket.customer_request
