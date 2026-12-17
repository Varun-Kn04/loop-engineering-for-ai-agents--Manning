"""Prepare support tickets and observations for model decisions.

Build model-facing requests without executing tools or determining whether
the investigation is complete.

Chapters 1 through 3.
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
