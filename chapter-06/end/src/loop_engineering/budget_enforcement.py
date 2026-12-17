"""Enforce task-wide budgets at operation boundaries.

The controller and all model roles share one account. Admission checks are
separate from accounting so denied operations do not count as attempts.

Chapter 5, Sections 5.3 and 5.4.
"""
from collections.abc import Callable
from time import monotonic
from typing import Literal

from loop_engineering.budget import BudgetSpec, ModelPricing, ResourceUsage
from loop_engineering.llm.usage import ModelUsage

BudgetReason = Literal[
    "ITERATIONS", "TOKENS", "TIME", "COST",
    "TOKEN_USAGE_UNKNOWN", "COST_USAGE_UNKNOWN",
]


class BudgetDenied(RuntimeError):
    """An operation was denied by policy, not a model execution failure."""

    def __init__(self, reason: BudgetReason) -> None:
        self.reason = reason
        super().__init__(f"Budget denied operation: {reason}")


class BudgetAccount:
    """Shared budget account for a sequential run.

    Checks neither reserve tokens nor cancel in-flight work.
    """

    def __init__(
        self,
        spec: BudgetSpec,
        usage: ResourceUsage,
        *,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.spec = spec
        self.usage = usage
        self._clock = clock
        self._started = clock()

    def refresh_elapsed(self) -> None:
        """Include time spent in models, tools and application code."""
        self.usage.elapsed_seconds = self._clock() - self._started

    def check_time(self) -> None:
        self.refresh_elapsed()
        limit = self.spec.max_seconds
        if limit is not None and self.usage.elapsed_seconds >= limit:
            raise BudgetDenied("TIME")

    def check_iteration(self) -> None:
        """Check iteration admission without counting a new cycle (Section 5.4)."""
        self.check_time()
        if self.usage.iterations_started >= self.spec.max_iterations:
            raise BudgetDenied("ITERATIONS")

    def start_iteration(self) -> None:
        """Count an admitted iteration before requesting a maker proposal."""
        self.check_iteration()
        self.usage.iterations_started += 1

    def start_harness_step(self) -> None:
        """Count an attempted harness step after checking its time budget."""
        self.check_time()
        self.usage.harness_steps += 1

    def check_model(self, pricing: ModelPricing | None) -> None:
        """Check active model limits without incrementing any counters."""
        self.check_time()
        # A known exhausted subtotal is sufficient to deny another call.
        if self.spec.max_tokens is not None:
            if self.usage.total_tokens >= self.spec.max_tokens:
                raise BudgetDenied("TOKENS")
            if not self.usage.tokens_complete:
                raise BudgetDenied("TOKEN_USAGE_UNKNOWN")
        if self.spec.max_cost_usd is not None:
            if self.usage.estimated_cost_usd >= self.spec.max_cost_usd:
                raise BudgetDenied("COST")
            if not self.usage.cost_complete or pricing is None:
                raise BudgetDenied("COST_USAGE_UNKNOWN")

    def start_model_call(self, pricing: ModelPricing | None) -> None:
        """Count a delegated attempt, not a denied request."""
        self.check_model(pricing)
        self.usage.model_calls_attempted += 1

    def finish_model_call(
        self, measurement: ModelUsage, pricing: ModelPricing | None
    ) -> None:
        """Reconcile consumption even when the attempted call failed."""
        self.usage.record_model_usage(measurement, pricing)
        self.refresh_elapsed()

    def overruns(self) -> tuple[BudgetReason, ...]:
        """Report actual excess, separately from reaching a limit exactly."""
        self.refresh_elapsed()
        reasons: list[BudgetReason] = []
        if self.usage.iterations_started > self.spec.max_iterations:
            reasons.append("ITERATIONS")
        if self.spec.max_tokens is not None and self.usage.total_tokens > self.spec.max_tokens:
            reasons.append("TOKENS")
        if self.spec.max_seconds is not None and self.usage.elapsed_seconds > self.spec.max_seconds:
            reasons.append("TIME")
        if self.spec.max_cost_usd is not None and self.usage.estimated_cost_usd > self.spec.max_cost_usd:
            reasons.append("COST")
        return tuple(reasons)
