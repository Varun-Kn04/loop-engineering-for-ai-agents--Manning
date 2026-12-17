"""Measure observed progress across completed iterations.

Track new evidence and compare each verified acceptance profile with a
previously achieved profile. The controller applies the stopping policy.

Chapter 5, Section 5.4.
"""
from dataclasses import dataclass, field
from typing import Literal

from loop_engineering.acceptance_verification import validate_acceptance
from loop_engineering.task_completion import CompletionReport
from loop_engineering.task_spec import TaskSpec
from loop_engineering.types import AcceptanceDecision

EvaluationChange = Literal[
    "NOT_EVALUATED", "UNAVAILABLE", "IMPROVED", "UNCHANGED",
    "REGRESSED", "INCOMPARABLE",
]


@dataclass(frozen=True)
class ProgressReport:
    """Describe the signals observed during one completed iteration."""

    new_evidence: tuple[str, ...]
    evaluation_change: EvaluationChange
    current_profile: tuple[str, ...] | None
    reference_profile: tuple[str, ...]
    consecutive_no_progress: int

    @property
    def made_progress(self) -> bool:
        return bool(self.new_evidence) or self.evaluation_change == "IMPROVED"


@dataclass
class ProgressState:
    """Retain historical evidence and a demonstrated acceptance profile."""

    seen_evidence: set[str] = field(default_factory=set)
    reference_profile: frozenset[str] = frozenset()
    consecutive_no_progress: int = 0
    history: list[ProgressReport] = field(default_factory=list)


def acceptance_profile(
    spec: TaskSpec, report: CompletionReport
) -> frozenset[str] | None:
    """Use PASS identities only from a valid, verified evaluation.

    None represents unavailable evaluation; an empty set represents a
    valid report with no passing requirements. Neither proves progress.
    """
    acceptance = report.acceptance
    if (report.budget_denial is not None
            or not report.verification.all_checks_pass
            or acceptance is None or acceptance.error is not None):
        return None
    # Reuse acceptance validation so both checks apply the same rules.
    required_ids = tuple(r.requirement_id for r in spec.completion_requirements)
    if acceptance.required_ids != required_ids:
        return None
    validated = validate_acceptance(spec, AcceptanceDecision(acceptance.judgments))
    if validated.error is not None:
        return None
    return frozenset(j.requirement_id for j in validated.judgments if j.status == "PASS")


class ProgressEvaluator:
    """Record evidence novelty or strict improvement over a reference profile."""

    def __init__(self, spec: TaskSpec, state: ProgressState) -> None:
        self.spec = spec
        self.state = state

    def observe(
        self,
        *,
        evidence: tuple[str, ...] = (),
        completion: CompletionReport | None = None,
    ) -> ProgressReport:
        """Record one completed iteration using only current findings.

        Do not pass a previous draft's report again for a tool iteration.
        """
        new_evidence = set(evidence) - self.state.seen_evidence
        self.state.seen_evidence.update(new_evidence)
        profile = None
        change: EvaluationChange = "NOT_EVALUATED"
        if completion is not None:
            profile = acceptance_profile(self.spec, completion)
            reference = self.state.reference_profile
            if profile is None:
                change = "UNAVAILABLE"
            elif profile > reference:
                # Store a profile achieved by one draft; never merge drafts.
                self.state.reference_profile = profile
                change = "IMPROVED"
            elif profile == reference:
                change = "UNCHANGED"
            elif profile < reference:
                change = "REGRESSED"
            else:
                change = "INCOMPARABLE"

        if new_evidence or change == "IMPROVED":
            self.state.consecutive_no_progress = 0
        else:
            self.state.consecutive_no_progress += 1

        report = ProgressReport(
            new_evidence=tuple(sorted(new_evidence)),
            evaluation_change=change,
            current_profile=tuple(sorted(profile)) if profile is not None else None,
            reference_profile=tuple(sorted(self.state.reference_profile)),
            consecutive_no_progress=self.state.consecutive_no_progress,
        )
        self.state.history.append(report)
        return report
