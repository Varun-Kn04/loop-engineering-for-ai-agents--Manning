"""Repeat harness steps until a draft or execution error is returned.

Carry earlier observations into each request. This loop has no budget,
progress check, or independent verification.

Chapter 2.
"""
from loop_engineering.harness import StarterHarness
from loop_engineering.types import AgentRequest, DraftResponse, Ticket


def run_until_draft(
    harness: StarterHarness, ticket: Ticket
) -> DraftResponse:
    """Return the first draft, carrying observations between steps."""
    observations = []
    while True:
        result = harness.run_step(AgentRequest(
            ticket=ticket,
            prior_observations=tuple(observations),
        ))
        if result.kind == "observation" and result.observation is not None:
            observations.append(result.observation)
        elif result.kind == "draft" and result.draft is not None:
            return result.draft
        else:
            raise RuntimeError(result.error or "Invalid step result")
