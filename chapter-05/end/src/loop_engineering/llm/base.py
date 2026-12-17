"""Define a common interface for requesting model decisions.

The interface separates provider-specific implementations from the
agent and exposes resource usage and failure classifications.

Chapter 5, Sections 5.3 and 5.5.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from loop_engineering.types import ModelDecision, ModelRequest
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.failure import FailureFinding, FailureKind


class ModelError(RuntimeError):
    """An expected error while requesting a model decision."""

    def __init__(self, message: str, *, kind: FailureKind = "MODEL_FAILURE") -> None:
        super().__init__(message)
        self.finding = FailureFinding(kind, message)


class TransientModelError(ModelError):
    """A model request failure explicitly classified as retryable."""

    def __init__(self, message: str) -> None:
        super().__init__(message, kind="TRANSIENT_MODEL")


class LanguageModel(ABC):
    """Common interface for requesting decisions from a model."""

    @abstractmethod
    def decide(self, request: ModelRequest) -> ModelDecision:
        """Return one project-defined decision for the current request."""
        raise NotImplementedError

    def reported_usage(self) -> ModelUsage:
        """Return consumption for the most recent attempted call.

        Implementations that report usage must reset measurements before
        each attempt, including attempts that raise ModelError.
        The default reports unknown consumption.
        """
        return ModelUsage()
