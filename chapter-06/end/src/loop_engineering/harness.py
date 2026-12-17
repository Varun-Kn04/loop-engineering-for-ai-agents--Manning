"""Validate and execute one support investigation step.

Enforce permitted actions, argument checks, trusted customer scope,
and required human authorization.
Return observations, structurally valid drafts, or classified failures;
the controller decides whether execution should continue.

Chapter 1; Chapter 5, Section 5.5; Chapter 6, Section 6.2.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from loop_engineering.agent import SupportAgent
from loop_engineering.approval import (
    ApprovalPolicy, ApprovalRequest, ApprovalResponse, REPAIR_ACTION,
    prepare_approval, require_approval,
)
from loop_engineering.databridge.repair import MappingRepairSimulation
from loop_engineering.databridge.tools import DataBridgeTools, ToolAccessDenied, ToolError
from loop_engineering.failure import FailureFinding
from loop_engineering.llm.base import ModelError
from loop_engineering.types import (
    AgentRequest,
    DraftDecision,
    DraftResponse,
    ROOT_CAUSE_CATEGORIES,
    StepResult,
    ModelDecision,
    Observation,
    Ticket,
    ToolCall,
)

RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


class InvalidToolArguments(ValueError):
    """A proposed tool call failed argument validation."""


class StarterHarness:
    """Handle one proposed action or draft without deciding task completion."""

    ALLOWED_TOOLS = {
        "inspect_sync_run",
        "inspect_rejected_records",
        "search_documentation",
    }

    def __init__(
        self, agent: SupportAgent, tools: DataBridgeTools, *,
        approval_policy: ApprovalPolicy | None = None,
        repair: MappingRepairSimulation | None = None,
        request_approval: Callable[[ApprovalRequest], ApprovalResponse | None] | None = None,
    ) -> None:
        self.agent = agent
        self.tools = tools
        self.approval_policy = approval_policy
        self.repair = repair
        self.request_approval = request_approval

    def run_step(self, request: AgentRequest) -> StepResult:
        # A harness invocation requests only one model decision.
        try:
            decision = self.agent.decide(request)
        except ModelError as exc:
            return StepResult(kind="error", error=f"model error: {exc}", failure=exc.finding)

        return self.handle_decision(request.ticket, decision)

    def handle_decision(
        self, ticket: Ticket, decision: ModelDecision
    ) -> StepResult:
        """Execute a proposed decision with all existing step-level checks.

        Plans can supply proposed decisions without a fresh model call for
        every action. Nothing in a plan bypasses the harness allowlist,
        argument validation, or trusted customer scope.
        """
        if isinstance(decision, ToolCall):
            return self._run_tool(ticket, decision)
        if isinstance(decision, DraftDecision):
            return self._check_draft(decision)
        return StepResult(
            kind="error",
            error="unsupported model decision",
            decision=decision,
            failure=FailureFinding("INVALID_PROPOSAL", "unsupported model decision"),
        )

    def _run_tool(self, ticket: Ticket, call: ToolCall) -> StepResult:
        if call.name == REPAIR_ACTION and self.approval_policy is not None:
            return self._run_approved_repair(ticket, call)
        # A proposal does not authorize an operation outside the allowlist.
        if call.name not in self.ALLOWED_TOOLS:
            return StepResult(
                kind="error",
                error=f"tool is not permitted: {call.name}",
                decision=call,
                failure=FailureFinding("PROHIBITED_ACTION", f"tool is not permitted: {call.name}"),
            )

        try:
            if call.name == "inspect_sync_run":
                self._validate_argument_names(call.arguments, {"run_id"})
                run_id = self._required_run_id(call.arguments)
                observation = self.tools.inspect_sync_run(
                    run_id=run_id,
                    # Scope is trusted application state, not a model argument.
                    customer_scope=ticket.customer_scope,
                )
            elif call.name == "inspect_rejected_records":
                self._validate_argument_names(call.arguments, {"run_id"})
                run_id = self._required_run_id(call.arguments)
                observation = self.tools.inspect_rejected_records(
                    run_id=run_id,
                    customer_scope=ticket.customer_scope,
                )
            else:
                self._validate_argument_names(call.arguments, {"query"})
                query = self._required_string(call.arguments, "query")
                observation = self.tools.search_documentation(query=query)
        except InvalidToolArguments as exc:
            finding = FailureFinding("INVALID_PROPOSAL", str(exc))
        except ToolAccessDenied as exc:
            finding = FailureFinding("PROHIBITED_ACTION", str(exc))
        except (OSError, KeyError, ToolError, ValueError) as exc:
            # A missing or unreadable source is not a malformed proposal.
            finding = FailureFinding("EVIDENCE_UNAVAILABLE", str(exc))
        else:
            return StepResult(kind="observation", observation=observation, decision=call)

        return StepResult(
            kind="error", error=finding.message, decision=call, failure=finding
        )


    def _run_approved_repair(self, ticket: Ticket, call: ToolCall) -> StepResult:
        """Validate scope, obtain authorization, then execute the exact request."""
        try:
            if self.approval_policy is None or self.repair is None:
                raise PermissionError("repair is not enabled")
            request = prepare_approval(self.approval_policy, ticket, call)
            # Check actual product ownership before involving the reviewer.
            self.repair.inspect_result(
                run_id=request.run_id, customer_scope=request.customer_scope,
            )
            response = self.request_approval(request) if self.request_approval else None
            require_approval(request, response)
            # Execute immutable approved arguments, not the mutable model proposal.
            self.repair.correct_mapping_and_resync(
                run_id=request.run_id, customer_scope=request.customer_scope,
                source_field=request.source_field,
            )
            result = self.repair.inspect_result(
                run_id=request.run_id, customer_scope=request.customer_scope,
            )
            return StepResult(
                kind="observation", decision=call,
                observation=Observation(source=REPAIR_ACTION, data=result),
            )
        except (PermissionError, ToolAccessDenied) as exc:
            finding = FailureFinding("PROHIBITED_ACTION", str(exc))
        except (OSError, KeyError, ToolError) as exc:
            finding = FailureFinding("EVIDENCE_UNAVAILABLE", str(exc))
        except ValueError as exc:
            finding = FailureFinding("INVALID_PROPOSAL", str(exc))
        return StepResult(kind="error", error=finding.message, decision=call, failure=finding)

    def _check_draft(self, decision: DraftDecision) -> StepResult:
        # These are structural checks only. They do not establish that the
        # diagnosis is correct or that the cited text supports the reply.
        error = self._draft_error(decision.draft)
        if error:
            return StepResult(kind="error", error=error, decision=decision,
                              failure=FailureFinding("INVALID_PROPOSAL", error))
        return StepResult(
            kind="draft",
            draft=decision.draft,
            decision=decision,
        )

    @staticmethod
    def _validate_argument_names(
        arguments: dict[str, object], expected: set[str]
    ) -> None:
        unexpected = set(arguments) - expected
        if unexpected:
            names = ", ".join(sorted(unexpected))
            raise InvalidToolArguments(f"unexpected tool argument(s): {names}")

    @classmethod
    def _required_run_id(cls, arguments: dict[str, object]) -> str:
        run_id = cls._required_string(arguments, "run_id")
        if not RUN_ID_PATTERN.fullmatch(run_id):
            raise InvalidToolArguments("run_id contains invalid characters")
        return run_id

    @staticmethod
    def _required_string(arguments: dict[str, object], name: str) -> str:
        value = arguments.get(name)
        if not isinstance(value, str) or not value.strip():
            raise InvalidToolArguments(f"{name} must be a non-empty string")
        return value

    @staticmethod
    def _draft_error(draft: DraftResponse) -> str | None:
        if draft.category not in ROOT_CAUSE_CATEGORIES:
            return f"invalid category: {draft.category}"
        if not draft.customer_reply.strip():
            return "customer_reply must be non-empty"
        if any(not citation.strip() for citation in draft.citations):
            return "citations must be non-empty references"
        return None
