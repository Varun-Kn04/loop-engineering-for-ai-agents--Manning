"""Provide scripted model decisions for examples and tests.

Replay a fixed sequence and retain requests so tests can inspect model
inputs without contacting a provider.

Chapters 1 and 2.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable

from loop_engineering.llm.base import LanguageModel, ModelError
from loop_engineering.types import ModelDecision, ModelRequest


class ScriptedLanguageModel(LanguageModel):
    """Replay prepared decisions, retain requests, and fail on exhaustion."""

    def __init__(self, decisions: Iterable[ModelDecision]) -> None:
        self._decisions = deque(decisions)

        self.requests: list[ModelRequest] = []

    def decide(self, request: ModelRequest) -> ModelDecision:
        self.requests.append(request)

        if not self._decisions:
            raise ModelError("No scripted model decision remains")

        return self._decisions.popleft()
