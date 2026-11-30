"""Define how the support agent communicates with a model.

This file defines LanguageModel, a common interface that any model
implementation must follow.

The agent needs a way to request decisions without depending on a
specific model provider. This interface keeps that dependency separate
from the agent and the rest of the application.

A caller sends a ModelRequest through decide() and receives a
ModelDecision containing a tool call, draft, plan, critique, or
claim-support judgment. The examples use scripted or deterministic
test models to provide decisions without calling a live model.

Chapter 4 changes:
- The existing interface also supports claim-support judgments through
  the extended ModelDecision type. The interface itself is unchanged.

This file does not call a model or execute tools. It only defines
the interface that model implementations must provide.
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
