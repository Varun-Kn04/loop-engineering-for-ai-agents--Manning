"""Handle one step of the support investigation.

This file contains the harness that checks the agent's proposed
actions, runs permitted tools, and checks draft responses.

It keeps the agent's decisions within the application's rules.
The harness governs one step. The loop decides whether another step is needed.
"""

from __future__ import annotations

import re

from loop_engineering.agent import SupportAgent
from loop_engineering.databridge.tools import DataBridgeTools, ToolError
from loop_engineering.llm.base import ModelError
from loop_engineering.types import (
    AgentRequest,
    DraftDecision,
    DraftResponse,
    ROOT_CAUSE_CATEGORIES,
    StepResult,
    ModelDecision,
    Ticket,
    ToolCall,
)

RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


class StarterHarness:
    """Check and handle one decision from the support agent.

    The agent can propose a tool operation or a draft response.
    A tool operation runs only if it is permitted and its arguments
    are valid. A draft is checked for the required response structure.

    Each call returns an observation, a draft, or an error.

    The harness does not check whether the explanation is correct
    or decide whether another investigation step is needed.
    """

    ALLOWED_TOOLS = {
        "inspect_sync_run",
        "inspect_rejected_records",
        "search_documentation",
    }

    def __init__(self, agent: SupportAgent, tools: DataBridgeTools) -> None:
        self.agent = agent
        self.tools = tools

    def run_step(self, request: AgentRequest) -> StepResult:
        # One invocation asks for exactly one decision. The harness never
        # calls the agent again after the resulting action or draft.
        try:
            decision = self.agent.decide(request)
        except ModelError as exc:
            return StepResult(kind="error", error=f"model error: {exc}")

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
        )

    def _run_tool(self, ticket: Ticket, call: ToolCall) -> StepResult:
        # A model proposal is not permission. Only explicitly allowed
        # read-only operations can cross the harness boundary.
        if call.name not in self.ALLOWED_TOOLS:
            return StepResult(
                kind="error",
                error=f"tool is not permitted: {call.name}",
                decision=call,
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
        except (FileNotFoundError, KeyError, ToolError, ValueError) as exc:
            return StepResult(kind="error", error=str(exc), decision=call)

        # Returning the observation ends this harness invocation. Deciding
        # whether another step is useful belongs to the loop, not the harness.
        return StepResult(
            kind="observation",
            observation=observation,
            decision=call,
        )

    def _check_draft(self, decision: DraftDecision) -> StepResult:
        # These are structural checks only. They do not establish that the
        # diagnosis is correct or that the cited text supports the reply.
        error = self._draft_error(decision.draft)
        if error:
            return StepResult(kind="error", error=error, decision=decision)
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
            raise ValueError(f"unexpected tool argument(s): {names}")

    @classmethod
    def _required_run_id(cls, arguments: dict[str, object]) -> str:
        run_id = cls._required_string(arguments, "run_id")
        if not RUN_ID_PATTERN.fullmatch(run_id):
            raise ValueError("run_id contains invalid characters")
        return run_id

    @staticmethod
    def _required_string(arguments: dict[str, object], name: str) -> str:
        value = arguments.get(name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")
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
