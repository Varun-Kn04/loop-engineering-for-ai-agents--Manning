"""Run a support investigation by repeatedly calling the harness.

This file contains our first loop. Instead of stopping after one
harness step, it keeps going and passes earlier observations into
the next request.

The loop continues when a tool returns an observation, stops when
the agent returns a draft, and raises an error if a step fails.

It does not check whether the investigation is making progress
or whether the draft correctly answers the customer's question.
There is also no execution limit in the loop itself.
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
