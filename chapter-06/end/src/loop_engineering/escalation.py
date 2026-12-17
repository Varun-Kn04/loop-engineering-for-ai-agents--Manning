"""Represent human assistance without transferring execution authority.

Chapter 6, Section 6.3. The controller owns interaction and stopping.
"""
from dataclasses import dataclass
from copy import deepcopy
from datetime import date
from typing import Literal

from loop_engineering.types import Observation, Ticket, ToolCall


@dataclass(frozen=True)
class EscalationPolicy:
    """Enable only the kinds of assistance supported by this run."""

    allow_clarification: bool = False
    allow_handoff: bool = False
    require_clarification: bool = False

    def __post_init__(self) -> None:
        if self.require_clarification and not self.allow_clarification:
            raise ValueError("Required clarification must also be permitted")


@dataclass(frozen=True)
class ClarificationRequest:
    ticket_id: str
    customer_scope: str
    run_id: str
    question: str
    reason: str
    choices: tuple[str, ...]
    evidence: tuple[Observation, ...]


@dataclass(frozen=True)
class ClarificationResponse:
    request: ClarificationRequest
    selected_field: str


@dataclass(frozen=True)
class HandoffRequest:
    ticket: Ticket
    reason: str
    unresolved_questions: tuple[str, ...]
    evidence: tuple[Observation, ...]
    attempted_actions: tuple[str, ...]
    failed_action: ToolCall


@dataclass(frozen=True)
class HandoffResponse:
    request: HandoffRequest
    decision: Literal["ACCEPTED", "REJECTED", "UNAVAILABLE"]


def validate_clarification(
    request: ClarificationRequest, response: ClarificationResponse | None
) -> str:
    """Return a supported choice, or reject the response."""
    # A human can resolve the ambiguity, but cannot expand the permitted choices.
    if (
        not isinstance(response, ClarificationResponse)
        or response.request != request
        or response.selected_field not in request.choices
    ):
        raise ValueError("No valid clarification for this request")
    return response.selected_field


def handoff_accepted(
    request: HandoffRequest, response: HandoffResponse | None
) -> bool:
    # Sending a request is not enough; someone must accept responsibility.
    return (
        isinstance(response, HandoffResponse)
        and response.request == request
        and response.decision == "ACCEPTED"
    )


def prepare_clarification(
    ticket: Ticket, observations: list[Observation]
) -> ClarificationRequest:
    """Ask about the supported ambiguity only after observing both candidates."""
    choices = ("account_created_date", "subscription_start_date")
    for observation in reversed(observations):
        if (observation.source != "inspect_rejected_records"
                or observation.data.get("run_id") != ticket.sync_run_id):
            continue
        records = observation.data.get("rejected_records", [])
        if not records:
            continue
        try:
            # Both choices must be technically valid before we ask about intent.
            for record in records:
                if record["failure"]["type"] != "MAPPING_FAILURE" or record["failure"]["field"] != "signup_date":
                    raise ValueError("Not the supported mapping ambiguity")
                for choice in choices:
                    date.fromisoformat(record["fields"][choice])
        except (KeyError, TypeError, ValueError):
            continue
        return ClarificationRequest(
            ticket.ticket_id, ticket.customer_scope, ticket.sync_run_id,
            "Which source field represents the intended signup date?",
            "Both source dates are valid; the intended business meaning is unknown.",
            choices, (deepcopy(observation),),
        )
    raise ValueError("No observed evidence of the supported mapping ambiguity")
