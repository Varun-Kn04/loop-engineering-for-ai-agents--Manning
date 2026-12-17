"""Resource limits, model pricing, and usage accounting.

Keep configured limits separate from measured consumption. Usage retains
known subtotals even when some measurements are unavailable.

Chapter 5, Section 5.3.
"""
from dataclasses import dataclass
from decimal import Decimal
from math import isfinite

from loop_engineering.llm.usage import ModelUsage


@dataclass(frozen=True)
class BudgetSpec:
    """Task-wide limits; None means the corresponding limit is disabled."""

    max_iterations: int
    max_tokens: int | None = None
    max_seconds: float | None = None
    max_cost_usd: Decimal | None = None

    def __post_init__(self) -> None:
        if type(self.max_iterations) is not int or self.max_iterations < 1:
            raise ValueError("Iteration limit must be a positive integer")
        if self.max_tokens is not None and (
            type(self.max_tokens) is not int or self.max_tokens < 0
        ):
            raise ValueError("Token limit must be a nonnegative integer")
        if self.max_seconds is not None and (
            type(self.max_seconds) not in (int, float)
            or not isfinite(self.max_seconds)
            or self.max_seconds < 0
        ):
            raise ValueError("Time limit must be finite and nonnegative")
        if self.max_cost_usd is not None and (
            not isinstance(self.max_cost_usd, Decimal)
            or not self.max_cost_usd.is_finite()
            or self.max_cost_usd < 0
        ):
            raise ValueError("Cost limit must be a finite nonnegative Decimal")


@dataclass(frozen=True)
class ModelPricing:
    """Configured USD per million tokens, not a provider invoice."""

    input_usd_per_million: Decimal
    output_usd_per_million: Decimal

    def __post_init__(self) -> None:
        for rate in (self.input_usd_per_million, self.output_usd_per_million):
            if not isinstance(rate, Decimal) or not rate.is_finite() or rate < 0:
                raise ValueError("Token prices must be finite nonnegative Decimals")

    def estimate(self, usage: ModelUsage) -> Decimal | None:
        """Estimate cost only when both token counts are available."""
        if usage.input_tokens is None or usage.output_tokens is None:
            return None
        return (
            usage.input_tokens * self.input_usd_per_million
            + usage.output_tokens * self.output_usd_per_million
        ) / Decimal(1_000_000)


@dataclass
class ResourceUsage:
    """Track known resource subtotals for one run.

    Missing measurements leave completeness flags false for the rest of the run.
    """

    iterations_started: int = 0
    model_calls_attempted: int = 0
    harness_steps: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    elapsed_seconds: float = 0.0
    estimated_cost_usd: Decimal = Decimal("0")
    input_tokens_complete: bool = True
    output_tokens_complete: bool = True
    tokens_complete: bool = True
    cost_complete: bool = True

    def record_model_usage(
        self, usage: ModelUsage, pricing: ModelPricing | None
    ) -> None:
        """Reconcile one attempted call; do not erase earlier uncertainty."""
        for name, flag in (
            ("input_tokens", "input_tokens_complete"),
            ("output_tokens", "output_tokens_complete"),
            ("total_tokens", "tokens_complete"),
        ):
            count = getattr(usage, name)
            if count is None:
                setattr(self, flag, False)
            else:
                setattr(self, name, getattr(self, name) + count)

        cost = pricing.estimate(usage) if pricing is not None else None
        if cost is None:
            self.cost_complete = False
        else:
            self.estimated_cost_usd += cost
