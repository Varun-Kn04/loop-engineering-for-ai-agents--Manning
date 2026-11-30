"""Provide a scripted model for examples and tests."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable

from loop_engineering.llm.base import LanguageModel, ModelError
from loop_engineering.types import ModelDecision, ModelRequest


class ScriptedLanguageModel(LanguageModel):
    """Return model decisions prepared in advance.

    Instead of generating a decision from the request, this model
    returns decisions from a predefined sequence.

    This makes the examples and tests predictable, without a live
    model choosing different actions on each run.

    Each request is saved so tests can inspect what the agent sent.
    If no prepared decisions remain, a ModelError is raised.
    """

    def __init__(self, decisions: Iterable[ModelDecision]) -> None:
        # Keep decisions in order and remove them one at a time.
        self._decisions = deque(decisions)

        # Save requests so tests can inspect what the agent sent.
        self.requests: list[ModelRequest] = []

    def decide(self, request: ModelRequest) -> ModelDecision:
        self.requests.append(request)

        # Stop clearly if the prepared decisions have run out.
        if not self._decisions:
            raise ModelError("No scripted model decision remains")

        return self._decisions.popleft()
