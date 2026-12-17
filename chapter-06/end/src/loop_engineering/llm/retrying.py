"""Retry transient model failures within the shared budget.

Place this wrapper outside BudgetedModel so every admitted attempt is
accounted for. Retries reuse the request without starting a new iteration.

Chapter 5, Section 5.5.
"""
from loop_engineering.budget_enforcement import BudgetDenied, BudgetReason
from loop_engineering.failure_policy import FailurePolicy
from loop_engineering.llm.base import LanguageModel, ModelError, TransientModelError
from loop_engineering.llm.budgeted import BudgetedModel
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.recovery_state import (
    ModelFailureEvent, ModelRole, RecoveryState, RetryOutcome,
)
from loop_engineering.types import ModelDecision, ModelRequest


class RetryingModel(LanguageModel):
    """Repeat only explicitly retryable model failures, with unchanged input."""

    def __init__(
        self,
        delegate: BudgetedModel,
        policy: FailurePolicy,
        state: RecoveryState,
        role: ModelRole,
    ) -> None:
        self.delegate = delegate
        self.policy = policy
        self.state = state
        self.role = role

    def decide(self, request: ModelRequest) -> ModelDecision:
        # Record a retry only after the budget admits its next attempt.
        pending: ModelError | None = None
        for attempt in range(1, self.policy.max_retries_per_call + 2):
            # The budgeted wrapper admits and accounts for every attempt.
            try:
                decision = self.delegate.decide(request)
            except BudgetDenied as exc:
                if pending is not None:
                    self._record(attempt - 1, pending, "BUDGET_DENIED", exc.reason)
                raise
            except ModelError as exc:
                if pending is not None:
                    self._record(attempt - 1, pending, "RETRY")
                    self.state.retries_started += 1
                if not isinstance(exc, TransientModelError):
                    self._record(attempt, exc, "NONRETRYABLE")
                    raise
                if attempt > self.policy.max_retries_per_call:
                    self._record(attempt, exc, "EXHAUSTED")
                    raise
                pending = exc
            else:
                if pending is not None:
                    self._record(attempt - 1, pending, "RETRY")
                    self.state.retries_started += 1
                return decision
        raise AssertionError("Retry loop must return or raise within its allowance")

    def _record(
        self, attempt: int, exc: ModelError, outcome: RetryOutcome,
        budget_reason: BudgetReason | None = None,
    ) -> None:
        self.state.model_failures.append(ModelFailureEvent(
            self.role, self.delegate.account.usage.iterations_started,
            attempt, exc.finding, outcome, budget_reason,
        ))

    def reported_usage(self) -> ModelUsage:
        """Usage for the last delegated attempt; total usage lives in the account."""
        return self.delegate.reported_usage()
