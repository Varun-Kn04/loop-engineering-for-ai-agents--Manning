"""Task specifications for DataBridge support tickets.

The caller selects the task type. Requirements describe what an explanation
must establish without supplying the case-specific answers.

Chapter 5, Section 5.1.
"""
from loop_engineering.task_spec import CompletionRequirement, TaskSpec
from loop_engineering.types import Ticket


def sync_explanation_spec(ticket: Ticket) -> TaskSpec:
    """Define completion requirements for a synchronization explanation."""
    if not ticket.sync_run_id:
        raise ValueError("A synchronization explanation needs a trusted run reference")
    return TaskSpec(
        goal=ticket.customer_request,
        completion_requirements=(
            CompletionRequirement(
                "R1", "Identify the synchronization run and describe its outcome."
            ),
            CompletionRequirement(
                "R2",
                "Account for the discrepancy between expected and successfully "
                "synchronized records, identifying rejected records where relevant.",
            ),
            CompletionRequirement(
                "R3",
                "Explain why the records were rejected using trusted run evidence "
                "and applicable documented rules.",
            ),
            CompletionRequirement(
                "R4",
                "Ensure the explanation is consistent with the proposed root-cause category.",
            ),
        ),
    )
