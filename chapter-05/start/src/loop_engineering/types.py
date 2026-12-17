"""Define data exchanged by the agent, model, harness, and loop.

Shared types describe requests, proposed work, observations, and scoped
verification judgments without executing actions or deciding completion.

Chapters 1 through 4.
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


@dataclass(frozen=True)
class ClaimSupportDecision:
    """A scoped judgment about whether supplied evidence supports a reply."""
    status: Literal["PASS", "FAIL", "INCONCLUSIVE"]
    finding: str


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
