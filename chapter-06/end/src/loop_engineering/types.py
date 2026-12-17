"""Define data exchanged by the agent, model, harness, and loop.

Model decisions describe proposed work or evaluation judgments. Step results
retain observations and classified failures without declaring task completion.
Shared types keep the component interfaces independent of provider SDKs.

Chapters 1 through 6.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, TypeAlias

from loop_engineering.failure import FailureFinding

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


# Each judgment corresponds to one declared requirement ID.
@dataclass(frozen=True)
class RequirementJudgment:
    requirement_id: str
    status: Literal["PASS", "FAIL", "INCONCLUSIVE"]
    finding: str


@dataclass(frozen=True)
class AcceptanceDecision:
    """Model-generated judgments, not authority to declare completion."""
    judgments: tuple[RequirementJudgment, ...]


@dataclass(frozen=True)
class ClarificationDecision:
    """Propose asking for missing business context; the controller validates it."""

    # The application constructs the actual question from trusted evidence.
    pass


ModelDecision: TypeAlias = (
    ClarificationDecision
    | ToolCall
    | DraftDecision
    | PlanDecision
    | ReflectionFeedback
    | ClaimSupportDecision
    | AcceptanceDecision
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
    failure: FailureFinding | None = field(default=None, kw_only=True)
