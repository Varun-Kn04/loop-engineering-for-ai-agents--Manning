"""Define the information shared by the support agent, model, and harness.

This file contains the data types used for support tickets, model
requests, proposed actions, observations, and results.

The agent, model, harness, and tools need to exchange information in
a consistent format. These types define what each piece of information
contains, so the components can work together.

The agent receives an AgentRequest and prepares a ModelRequest.
The model returns a project-defined decision: a tool call, draft,
plan, critique, or claim-support judgment.

The harness handles tool calls and drafts, the loop owns plans and
critique feedback, and the verifier handles claim-support judgments.

Chapter 4 changes:
- Introduce ClaimSupportDecision for model-based verification.
- Extend ModelDecision to include the claim-support judgment.

This file only defines the data types. It does not execute tools,
check whether an answer is correct, or decide whether the
investigation should continue.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, TypeAlias

ROOT_CAUSE_CATEGORIES = {
    "SOURCE_DATA",
    "MAPPING_CONFIGURATION",
    "DESTINATION_AVAILABILITY",
    "AUTHORIZATION",
    "UNDETERMINED",
}


@dataclass(frozen=True)
class Ticket:
    ticket_id: str
    customer_scope: str
    customer_request: str
    sync_run_id: str | None = None


@dataclass(frozen=True)
class Observation:
    source: str
    data: dict[str, Any]


@dataclass(frozen=True)
class DraftResponse:
    category: str
    customer_reply: str
    citations: tuple[str, ...] = ()


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class DraftDecision:
    draft: DraftResponse


@dataclass(frozen=True)
class PlanDecision:
    # An ordered proposal, not a permission to execute these actions.
    actions: tuple[ToolCall, ...]


@dataclass(frozen=True)
class ReflectionFeedback:
    # Model-suggested critique, not an authoritative acceptance check.
    issues: tuple[str, ...] = ()
    follow_up_actions: tuple[ToolCall, ...] = ()


# Chapter 4: Structured judgment returned by the model-based checker.
@dataclass(frozen=True)
class ClaimSupportDecision:
    """A scoped judgment about whether supplied evidence supports a reply."""
    status: Literal["PASS", "FAIL", "INCONCLUSIVE"]
    finding: str


# Chapter 4: Extend the existing model decisions to support verification.
ModelDecision: TypeAlias = (
    ToolCall
    | DraftDecision
    | PlanDecision
    | ReflectionFeedback
    | ClaimSupportDecision
)


@dataclass(frozen=True)
class AgentRequest:
    # The agent works with support-domain objects and prior evidence.
    ticket: Ticket
    prior_observations: tuple[Observation, ...] = ()


@dataclass(frozen=True)
class ModelRequest:
    # The model boundary receives model-facing content, not DataBridge objects.
    instructions: str
    input_text: str


@dataclass(frozen=True)
class StepResult:
    # A step can return evidence, a proposed draft, or an explicit error.
    # None of these outcomes means that the overall ticket is resolved.
    kind: Literal["observation", "draft", "error"]
    observation: Observation | None = None
    draft: DraftResponse | None = None
    error: str | None = None
    decision: ModelDecision | None = field(default=None, repr=False)
