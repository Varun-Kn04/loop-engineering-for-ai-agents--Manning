"""Evaluate task completion using verification and acceptance checks.

Run acceptance checks only after coordinated verification passes. Retain
available findings when a budget denies a later evaluation stage.

Chapter 5, Sections 5.2 and 5.3.
"""
from dataclasses import dataclass

from loop_engineering.acceptance_verification import AcceptanceReport, verify_acceptance
from loop_engineering.budget_enforcement import BudgetAccount, BudgetDenied, BudgetReason
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.draft_verification import (
    CoordinatedVerificationReport, verify_draft,

)
from loop_engineering.claim_support_verification import verify_claim_support
from loop_engineering.llm.base import LanguageModel
from loop_engineering.task_spec import TaskSpec
from loop_engineering.types import DraftResponse, Ticket


@dataclass(frozen=True)
class CompletionReport:
    """Retain the two stages of evaluation without declaring a run outcome."""
    verification: CoordinatedVerificationReport
    acceptance: AcceptanceReport | None
    budget_denial: BudgetReason | None = None

    @property
    def complete(self) -> bool:
        """Successful completion requires both stages to pass."""
        return (
            self.budget_denial is None
            and self.verification.all_checks_pass
            and self.acceptance is not None
            and self.acceptance.all_requirements_pass
        )


def evaluate_completion(
    spec: TaskSpec,
    draft: DraftResponse,
    ticket: Ticket,
    store: DataBridgeStore,
    claim_judge: LanguageModel,
    acceptance_judge: LanguageModel,
    *,
    account: BudgetAccount | None = None,
) -> CompletionReport:
    """Assess a proposed draft and retain findings if a later stage is denied.

    The optional account checks time before each evaluation stage.
    BudgetedModel checks model limits immediately before delegation.
    """
    if account is not None:
        account.check_time()
    deterministic = verify_draft(draft, ticket, store)
    verification = CoordinatedVerificationReport(deterministic, None)
    acceptance = None
    try:
        if deterministic.all_implemented_checks_pass:
            if account is not None:
                account.check_time()
            claim = verify_claim_support(draft, store, claim_judge, ticket=ticket)
            verification = CoordinatedVerificationReport(deterministic, claim)
        if verification.all_checks_pass:
            if account is not None:
                account.check_time()
            acceptance = verify_acceptance(spec, draft, ticket, store, acceptance_judge)
    except BudgetDenied as exc:
        # Preserve completed checks; a skipped check is not an inconclusive judgment.
        return CompletionReport(verification, acceptance, exc.reason)
    return CompletionReport(verification, acceptance)
