"""Wrap a model with shared budget checks and usage accounting.

Check the budget before delegating each request and record consumption afterward,
including failed attempts. Leave completion decisions to the controller.

Chapter 5, Section 5.3.
"""
from loop_engineering.budget import ModelPricing
from loop_engineering.budget_enforcement import BudgetAccount
from loop_engineering.llm.base import LanguageModel
from loop_engineering.llm.usage import ModelUsage
from loop_engineering.types import ModelDecision, ModelRequest


class BudgetedModel(LanguageModel):
    """Apply one run's shared budget to an underlying model."""

    def __init__(
        self,
        delegate: LanguageModel,
        account: BudgetAccount,
        pricing: ModelPricing | None = None,
    ) -> None:
        self.delegate = delegate
        self.account = account
        self.pricing = pricing
        self._usage = ModelUsage()

    def decide(self, request: ModelRequest) -> ModelDecision:
        # Reset usage even if the budget denies this request.
        self._usage = ModelUsage()
        self.account.start_model_call(self.pricing)
        try:
            return self.delegate.decide(request)
        finally:
            # Account for failures and overruns without discarding returned decisions.
            try:
                measurement = self.delegate.reported_usage()
                if isinstance(measurement, ModelUsage):
                    self._usage = measurement
            except Exception:
                # Keep usage unknown without masking the original model error.
                pass
            self.account.finish_model_call(self._usage, self.pricing)

    def reported_usage(self) -> ModelUsage:
        return self._usage
