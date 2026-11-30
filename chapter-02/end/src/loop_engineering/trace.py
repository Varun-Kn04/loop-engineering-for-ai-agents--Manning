"""Build execution records for completed investigation steps.

This file defines the format used to record what happened during
a harness step, including the operation requested, the result,
the observations collected, and the time taken.

The instrumented loop calls finished_event() after a step returns.
The resulting dictionary can be written to a trace file or used
to examine the investigation afterward.

These records describe what happened. They do not determine
whether the investigation is progressing or the answer is correct.
"""
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from loop_engineering.loop_state import LoopState
from loop_engineering.types import DraftDecision, StepResult, ToolCall

Event = dict[str, Any]
EventSink = Callable[[Event], None]


def finished_event(
    state: LoopState, result: StepResult, elapsed_ms: float
) -> Event:
    """Build an event describing one completed step.

    The event includes the requested operation, its arguments,
    the returned observation or draft, any error, the number of
    observations retained, and the elapsed time.
    """
    decision = result.decision
    if isinstance(decision, ToolCall):
        operation, arguments = decision.name, dict(decision.arguments)
    elif isinstance(decision, DraftDecision):
        operation, arguments = "draft_response", {}
    else:
        operation, arguments = None, {}
    return {
        "event": "step_finished",
        "ticket_id": state.ticket.ticket_id,
        "iteration": state.iteration,
        "operation": operation,
        "arguments": arguments,
        "result_kind": result.kind,
        "observation_count": len(state.observations),
        "observation": asdict(result.observation)
        if result.observation is not None else None,
        "draft": asdict(result.draft) if result.draft is not None else None,
        "error": result.error,
        "elapsed_ms": elapsed_ms,
    }
