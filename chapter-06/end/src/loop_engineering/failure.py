"""Represent failures using provider-independent classifications.

Components report what went wrong; the controller applies the recovery
policy. A failure finding does not authorize another attempt.

Chapter 5, Section 5.5.
"""
from dataclasses import dataclass
from typing import Literal

FailureKind = Literal[
    "TRANSIENT_MODEL", "MODEL_FAILURE", "INVALID_MODEL_RESPONSE",
    "INVALID_PROPOSAL", "PROHIBITED_ACTION", "EVIDENCE_UNAVAILABLE",
    "UNVERIFIED_DRAFT", "EVALUATION_UNAVAILABLE",
]


@dataclass(frozen=True)
class FailureFinding:
    kind: FailureKind
    message: str
