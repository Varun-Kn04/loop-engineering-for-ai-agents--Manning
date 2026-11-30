"""Prepare the support ticket and observations for the model.

This file defines SupportAgent, which prepares the context the model
needs to decide what to do next.

The ticket and tool results are stored as structured data. SupportAgent
takes that information and builds a ModelRequest with instructions,
the customer's question, the sync run reference, and any observations
collected so far.

The harness calls SupportAgent.decide() for reason-act decisions. Other
strategies call request_decision() with task-specific instructions while
keeping the same LanguageModel boundary.

This agent does not execute tools, check whether an answer is
correct, or decide whether the investigation should continue.
"""

from __future__ import annotations

import json

from loop_engineering.llm.base import LanguageModel
from loop_engineering.types import AgentRequest, ModelDecision, ModelRequest


class SupportAgent:
    """Prepare DataBridge support work for the language model."""

    def __init__(self, model: LanguageModel) -> None:
        self.model = model

    def decide(self, request: AgentRequest) -> ModelDecision:
        """Request one reason-act decision, as in Chapter 2."""
        return self.request_decision(
            request,
            instructions=(
                "Choose one next step for this support ticket: request one "
                "read-only tool action or propose a draft response."
            ),
        )

    def request_decision(
        self,
        request: AgentRequest,
        *,
        instructions: str,
        extra_context: str = "",
    ) -> ModelDecision:
        """Build a model request with strategy-specific instructions
        and optional context, then request one decision.
        """
        input_text = self.context_text(request)
        if extra_context:
            input_text += "\n" + extra_context
        return self.model.decide(
            ModelRequest(instructions=instructions, input_text=input_text)
        )

    @staticmethod
    def context_text(request: AgentRequest) -> str:
        """Convert ticket details and prior observations into model-facing text."""
        ticket = request.ticket
        parts = [
            f"Ticket: {ticket.ticket_id}",
            f"Customer request: {ticket.customer_request}",
        ]
        if ticket.sync_run_id:
            parts.append(f"Trusted sync run: {ticket.sync_run_id}")
        if request.prior_observations:
            parts.append("Prior observations:")
            for observation in request.prior_observations:
                data = json.dumps(observation.data, sort_keys=True)
                parts.append(f"- {observation.source}: {data}")
        return "\n".join(parts)
