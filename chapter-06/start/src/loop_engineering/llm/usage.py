"""Provider-independent model usage accounting.

Missing measurements remain unknown rather than becoming zero. Total token
usage may be known even when the breakdown needed for pricing is unavailable.

Chapter 5, Section 5.3.
"""
from dataclasses import dataclass
from collections.abc import Mapping


def _count(value: object) -> int | None:
    # Reject booleans, negative values and noninteger measurements.
    return value if type(value) is int and value >= 0 else None


@dataclass(frozen=True)
class ModelUsage:
    """Usage associated with the most recent attempted model call."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None

    def __post_init__(self) -> None:
        for value in (self.input_tokens, self.output_tokens, self.total_tokens):
            if value is not None and _count(value) is None:
                raise ValueError("Token counts must be nonnegative integers or None")
        # For our accounting convention, total means input plus output.
        if self.input_tokens is not None and self.output_tokens is not None:
            expected = self.input_tokens + self.output_tokens
            if self.total_tokens is None:
                object.__setattr__(self, "total_tokens", expected)
            elif self.total_tokens != expected:
                raise ValueError("Token total disagrees with the breakdown")
        elif self.total_tokens is not None and self.total_tokens < max(
            self.input_tokens or 0, self.output_tokens or 0
        ):
            raise ValueError("Token total is smaller than a known component")

    @classmethod
    def from_counts(cls, counts: Mapping[str, object]) -> "ModelUsage":
        """Normalize adapter measurements; reject inconsistent totals."""
        try:
            return cls(
                input_tokens=_count(counts.get("input_tokens")),
                output_tokens=_count(counts.get("output_tokens")),
                total_tokens=_count(counts.get("total_tokens")),
            )
        except ValueError:
            # Contradictory measurements cannot establish reliable usage.
            return cls()
