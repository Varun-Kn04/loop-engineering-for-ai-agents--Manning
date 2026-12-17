"""Maintain explicit investigation state across harness steps.

Retain observations and returned results for later inspection without
changing the naive loop's continuation or completion rules.

Chapter 2.
"""
from loop_engineering.harness import StarterHarness
from loop_engineering.loop_state import LoopState
from loop_engineering.types import AgentRequest, DraftResponse, StepResult


def take_step(harness: StarterHarness, state: LoopState) -> StepResult:
    """Request one step using retained observations and update the state."""
    request = AgentRequest(
        ticket=state.ticket,
        prior_observations=tuple(state.observations),
    )
    result = harness.run_step(request)
    retain_step_result(state, result)
    return result


def retain_step_result(state: LoopState, result: StepResult) -> None:
    """Retain a returned harness result without requesting another decision."""
    # Count returned steps, not attempts that raised before returning.
    state.iteration += 1
    state.last_result = result
    observation = result.observation
    if result.kind == "observation" and observation is not None:
        state.observations.append(observation)


def run_stateful_loop(
    harness: StarterHarness, state: LoopState
) -> DraftResponse:
    """Continue after observations and return the first proposed draft."""
    while True:
        result = take_step(harness, state)
        if result.kind == "observation" and result.observation is not None:
            continue
        if result.kind == "draft" and result.draft is not None:
            return result.draft
        raise RuntimeError(result.error or "Invalid step result")
