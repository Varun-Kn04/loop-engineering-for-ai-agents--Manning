"""Classify unsuccessful draft evaluations for recovery.

Distinguish failed checks from unavailable or inconclusive judgments.
An inconclusive judgment does not establish that the draft is incorrect.

Chapter 5, Section 5.5.
"""
from loop_engineering.failure import FailureFinding
from loop_engineering.task_completion import CompletionReport


def evaluation_failure(report: CompletionReport) -> FailureFinding | None:
    """Classify a nonterminal evaluation, not a budget interruption."""
    if report.complete or report.budget_denial is not None:
        return None
    checks = [report.verification.deterministic.category,
              report.verification.deterministic.citations]
    if report.verification.claim_support is not None:
        checks.append(report.verification.claim_support)
    # Inconclusive evidence is not a finding that the draft is wrong.
    if any(check.status == "INCONCLUSIVE" for check in checks):
        return FailureFinding("EVALUATION_UNAVAILABLE",
                              "Verification could not establish a judgment")
    if any(check.status == "FAIL" for check in checks):
        return FailureFinding("UNVERIFIED_DRAFT", "Verification checks failed")
    acceptance = report.acceptance
    if (acceptance is None or acceptance.error is not None
            or any(j.status == "INCONCLUSIVE" for j in acceptance.judgments)):
        return FailureFinding("EVALUATION_UNAVAILABLE",
                              "Acceptance could not establish all judgments")
    if any(j.status == "FAIL" for j in acceptance.judgments):
        return FailureFinding("UNVERIFIED_DRAFT", "Completion requirements not satisfied")
    return FailureFinding("EVALUATION_UNAVAILABLE", "Completion not established")
