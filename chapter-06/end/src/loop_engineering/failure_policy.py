"""Define limits for retries and repairs.

Retries repeat a model request within an iteration. Repairs require a
new iteration. Recovery state records how much of each allowance is used.

Chapter 5, Section 5.5.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class FailurePolicy:
    max_retries_per_call: int
    max_repairs: int

    def __post_init__(self) -> None:
        for value in (self.max_retries_per_call, self.max_repairs):
            if type(value) is not int or value < 0:
                raise ValueError("Recovery allowances must be nonnegative integers")
