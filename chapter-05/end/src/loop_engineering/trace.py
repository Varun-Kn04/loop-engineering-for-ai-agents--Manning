"""Build execution records for investigation steps.

Capture requested operations, results, observations, and elapsed time.
These records describe execution rather than establish progress or success.

Chapter 2.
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
    """Record the result and elapsed time of a completed step."""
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
