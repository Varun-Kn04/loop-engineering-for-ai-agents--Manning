"""Translate an admitted trigger into an ordinary support-loop execution.

Chapter 6, Section 6.4. No scheduler or event transport is implemented here.
"""
from dataclasses import dataclass
from collections.abc import Callable, Mapping
from typing import Literal

from loop_engineering.budget import BudgetSpec
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.escalation import (
    EscalationPolicy, ClarificationRequest, ClarificationResponse,
    HandoffRequest, HandoffResponse,
)
from loop_engineering.llm.base import LanguageModel
from loop_engineering.loop_contract import LoopContract
from loop_engineering.loop_controller import run_budgeted_loop
from loop_engineering.loop_state import LoopState
from loop_engineering.task_spec import TaskSpec, CompletionRequirement

TriggerKind = Literal["MANUAL", "SCHEDULED", "EVENT"]


@dataclass(frozen=True)
class Trigger:
    kind: TriggerKind
    ticket_id: str


@dataclass(frozen=True)
class ExecutionProfile:
    """Trusted application configuration, never supplied by an event payload."""

    store: DataBridgeStore
    customer_scope: str
    requirements: tuple[CompletionRequirement, ...]
    budget: BudgetSpec
    escalation: EscalationPolicy | None = None


@dataclass(frozen=True)
class TriggeredExecution:
    trigger: Trigger
    state: LoopState


def execute_trigger(
    trigger: Trigger,
    profiles: Mapping[str, ExecutionProfile],
    maker: LanguageModel,
    claim_judge: LanguageModel,
    acceptance_judge: LanguageModel,
    *,
    human_clarification: Callable[[ClarificationRequest], ClarificationResponse | None] | None = None,
    human_handoff: Callable[[HandoffRequest], HandoffResponse | None] | None = None,
) -> TriggeredExecution:
    """Run one admitted ticket using its application-defined execution profile."""
    if trigger.kind not in ("MANUAL", "SCHEDULED", "EVENT"):
        raise ValueError("Unsupported trigger kind")
    # The caller supplies a trusted, already authorized set of eligible tickets.
    # A trigger cannot choose a data directory, budget, or permission policy.
    profile = profiles.get(trigger.ticket_id)
    if profile is None:
        raise ValueError("Ticket is not eligible for triggered execution")
    ticket = profile.store.load_ticket(trigger.ticket_id)
    if ticket.ticket_id != trigger.ticket_id or ticket.customer_scope != profile.customer_scope:
        raise ValueError("Ticket identity or customer scope does not match execution profile")

    contract = LoopContract(
        TaskSpec(ticket.customer_request, profile.requirements),
        profile.budget,
        escalation=profile.escalation,
    )
    # All three initiation mechanisms enter the same controller.
    state = run_budgeted_loop(
        contract, ticket, profile.store, maker, claim_judge, acceptance_judge,
        human_clarification=human_clarification, human_handoff=human_handoff,
    )
    return TriggeredExecution(trigger, state)
