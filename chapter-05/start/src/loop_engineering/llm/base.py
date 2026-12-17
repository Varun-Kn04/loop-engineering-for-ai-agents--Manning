"""Define a common interface for requesting model decisions.

Keep provider-specific implementations separate from the agent and other
application components.

Chapters 1 through 4.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from loop_engineering.types import ModelDecision, ModelRequest


class ModelError(RuntimeError):
    """An expected error while requesting a model decision."""


class LanguageModel(ABC):
    """Common interface for requesting decisions from a model."""

    @abstractmethod
    def decide(self, request: ModelRequest) -> ModelDecision:
        """Return one project-defined decision for the current request."""
        raise NotImplementedError
