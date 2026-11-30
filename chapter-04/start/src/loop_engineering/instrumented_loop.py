"""Record what happens as the support investigation runs.

This file adds execution tracing to the stateful loop. It records
when each step starts, what result comes back, how long it took,
and whether an exception interrupted execution.

The loop still uses the same rules as before. It continues after
an observation, returns a draft, and raises an error when a step
fails.

These records help us understand the investigation, but they do
not tell us whether the work is progressing or the answer is correct.
"""
from time import perf_counter

from loop_engineering.harness import StarterHarness
from loop_engineering.loop_state import LoopState
from loop_engineering.stateful_loop import take_step
from loop_engineering.trace import EventSink, finished_event
from loop_engineering.types import DraftResponse, StepResult


def record_step(
    harness: StarterHarness, state: LoopState, emit: EventSink
) -> StepResult:
    """Run one step and record what happened.

    Record the start before calling the harness. If the step returns,
    record its result and elapsed time. If it raises an exception,
    record the error and raise it again.
    """
    # Record the attempt before the harness can return or raise.
    attempt = state.iteration + 1
    emit({"event": "step_started", "iteration": attempt,
          "ticket_id": state.ticket.ticket_id})
    started = perf_counter()
    try:
        result = take_step(harness, state)
    except Exception as exc:
        emit({"event": "step_raised", "iteration": attempt,
              "error_type": type(exc).__name__, "error": str(exc),
              "ticket_id": state.ticket.ticket_id})
        # Record the error, then let the caller handle the exception.
        raise
    elapsed_ms = (perf_counter() - started) * 1000
    emit(finished_event(state, result, elapsed_ms))
    return result


def run_instrumented_loop(
    harness: StarterHarness, state: LoopState, emit: EventSink
) -> DraftResponse:
    """Run the stateful loop while recording its execution.

    The loop records when the investigation begins and why it ends.
    It continues after observations and returns when a draft is
    available, just as the earlier stateful loop does.
    """
    emit({"event": "loop_started", "ticket_id": state.ticket.ticket_id,
          "goal": state.goal})
    while True:
        result = record_step(harness, state, emit)
        if result.kind == "observation" and result.observation is not None:
            continue
        if result.kind == "draft" and result.draft is not None:
            # A returned draft is not the same as verified success.
            emit({"event": "loop_returned", "reason": "draft_returned",
                  "ticket_id": state.ticket.ticket_id,
                  "iteration": state.iteration})
            return result.draft
        emit({"event": "loop_raised", "reason": "step_error",
              "ticket_id": state.ticket.ticket_id,
              "iteration": state.iteration, "error": result.error})
        raise RuntimeError(result.error or "Invalid step result")
