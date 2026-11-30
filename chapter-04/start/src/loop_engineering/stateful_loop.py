"""Run the investigation using an explicit LoopState.

This file builds on the naive loop by keeping the ticket, iteration
count, observations, and latest result in one state object.

Each step uses the current state to prepare the next request. After
the harness returns, the state is updated with what happened.

The loop still continues after an observation, returns a draft when
one is available, and raises an error if a step fails.

Having explicit state makes the investigation easier to inspect,
but it does not tell the loop whether it is making progress or
whether the draft is correct.
"""
from loop_engineering.harness import StarterHarness
from loop_engineering.loop_state import LoopState
from loop_engineering.types import AgentRequest, DraftResponse, StepResult


def take_step(harness: StarterHarness, state: LoopState) -> StepResult:
    """Run one harness step and update the state.

    The function builds a request using the ticket and observations
    already in LoopState. After the harness returns, it records the
    completed iteration, saves the latest result, and adds any new
    observation to the state.
    """
    request = AgentRequest(
        ticket=state.ticket,
        prior_observations=tuple(state.observations),
    )
    result = harness.run_step(request)
    retain_step_result(state, result)
    return result


def retain_step_result(state: LoopState, result: StepResult) -> None:
    """Record a returned harness result and update loop state.

    Count the step, retain the latest result, and save any observation.
    This function does not request another model decision.
    """
    # Count returned steps, not attempts that raised before returning.
    state.iteration += 1
    state.last_result = result
    observation = result.observation
    if result.kind == "observation" and observation is not None:
        state.observations.append(observation)


def run_stateful_loop(
    harness: StarterHarness, state: LoopState
) -> DraftResponse:
    """Continue the investigation using the shared state.

    The loop calls take_step() repeatedly. It continues after an
    observation, returns when a draft is available, and raises an
    error if a step fails.
    """
    while True:
        result = take_step(harness, state)
        if result.kind == "observation" and result.observation is not None:
            continue
        if result.kind == "draft" and result.draft is not None:
            return result.draft
        raise RuntimeError(result.error or "Invalid step result")
