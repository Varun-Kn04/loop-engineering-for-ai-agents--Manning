"""Evaluate task completion using verification and acceptance checks.

Check required repair outcomes before model-based evaluation. Run acceptance
checks only after coordinated verification passes. Retain
available findings when a budget denies a later evaluation stage.

Chapter 5, Sections 5.2 and 5.3; Chapter 6, Sections 6.2 and 6.3.
"""
from dataclasses import dataclass

from loop_engineering.acceptance_verification import AcceptanceReport, verify_acceptance
from loop_engineering.budget_enforcement import BudgetAccount, BudgetDenied, BudgetReason
from loop_engineering.databridge.repair import MappingRepairSimulation, verify_repair
from loop_engineering.verification import VerificationResult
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
    """Retain verification and acceptance findings without declaring a run outcome."""
    verification: CoordinatedVerificationReport
    acceptance: AcceptanceReport | None
    budget_denial: BudgetReason | None = None

    repair_check: VerificationResult | None = None

    @property
    def complete(self) -> bool:
        """Successful completion requires every applicable check to pass."""
        return (
            self.budget_denial is None
            and (self.repair_check is None or self.repair_check.status == "PASS")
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
    repair: MappingRepairSimulation | None = None,
    clarification_evidence: dict | None = None,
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
    repair_check = None
    repair_evidence = None
    if repair is not None:
        # A model judgment cannot substitute for checking the product state.
        repair_check = verify_repair(repair, ticket)
        if repair_check.status != "PASS":
            return CompletionReport(verification, None, repair_check=repair_check)
        repair_evidence = repair.inspect_result(
            run_id=ticket.sync_run_id, customer_scope=ticket.customer_scope,
        )
    try:
        if deterministic.all_implemented_checks_pass:
            if account is not None:
                account.check_time()
            claim = verify_claim_support(draft, store, claim_judge, ticket=ticket, repair_evidence=repair_evidence, clarification_evidence=clarification_evidence)
            verification = CoordinatedVerificationReport(deterministic, claim)
        if verification.all_checks_pass:
            if account is not None:
                account.check_time()
            # Acceptance needs the same validated human intent as claim verification.
            acceptance = verify_acceptance(
                spec, draft, ticket, store, acceptance_judge,
                repair_evidence=repair_evidence,
                clarification_evidence=clarification_evidence,
            )
    except BudgetDenied as exc:
        # Preserve completed checks; a skipped check is not an inconclusive judgment.
        return CompletionReport(verification, acceptance, exc.reason, repair_check)
    return CompletionReport(verification, acceptance, repair_check=repair_check)
