"""Define the tolerance for consecutive iterations without observed progress.

The controller checks the threshold before starting another iteration.
Reaching it does not establish that the task is impossible.

Chapter 5, Section 5.4.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class FutilitySpec:
    """Number of consecutive no-progress iterations that triggers futility."""

    max_no_progress_iterations: int

    def __post_init__(self) -> None:
        if (type(self.max_no_progress_iterations) is not int
                or self.max_no_progress_iterations < 1):
            raise ValueError("Futility tolerance must be a positive integer")

    def threshold_reached(self, consecutive_no_progress: int) -> bool:
        return consecutive_no_progress >= self.max_no_progress_iterations
