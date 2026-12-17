"""Declare and enforce approval for the simulated repair.

Chapter 6, Section 6.2. Requests and decisions are application-owned;
model output cannot grant authorization.
"""
from dataclasses import dataclass
from typing import Literal

from loop_engineering.types import Ticket, ToolCall

REPAIR_ACTION = "correct_mapping_and_resync"


@dataclass(frozen=True)
class ApprovalPolicy:
    """Opt in to the supported consequential action for this run."""

    allow_mapping_repair: bool = False


@dataclass(frozen=True)
class ApprovalRequest:
    # Bind authorization to trusted ticket scope and the exact repair arguments.
    ticket_id: str
    customer_scope: str
    run_id: str
    source_field: str
    action: str = REPAIR_ACTION


@dataclass(frozen=True)
class ApprovalResponse:
    request: ApprovalRequest
    decision: Literal["APPROVED", "REJECTED", "UNAVAILABLE"]


def prepare_approval(
    policy: ApprovalPolicy, ticket: Ticket, call: ToolCall
) -> ApprovalRequest:
    """Validate the proposed action before asking a human."""
    # Approval cannot grant permission for an action excluded by policy.
    if not policy.allow_mapping_repair or call.name != REPAIR_ACTION:
        raise PermissionError("action is not permitted by the approval policy")
    if set(call.arguments) != {"run_id", "source_field"}:
        raise ValueError("repair requires exactly run_id and source_field")
    run_id = call.arguments["run_id"]
    source_field = call.arguments["source_field"]
    # Use the application's trusted run reference, not a model-selected target.
    if not isinstance(run_id, str) or not ticket.sync_run_id or run_id != ticket.sync_run_id:
        raise PermissionError("repair must target the trusted ticket run")
    if source_field != "signup_date":
        raise ValueError("unsupported source field for this repair scenario")
    return ApprovalRequest(ticket.ticket_id, ticket.customer_scope, run_id, source_field)


def require_approval(
    request: ApprovalRequest, response: ApprovalResponse | None
) -> None:
    """Deny missing, rejected or mismatched authorization."""
    # A positive decision for another request does not authorize this action.
    if (
        not isinstance(response, ApprovalResponse)
        or response.request != request
        or response.decision != "APPROVED"
    ):
        raise PermissionError("specific action has not been approved")
