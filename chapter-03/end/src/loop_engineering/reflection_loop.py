"""A single critique-and-revision pass around the Chapter 2 reason-act loop.

Reflection is feedback from the producing model, not independent task
verification. Every proposed follow-up action still crosses the harness.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from time import perf_counter

from loop_engineering.harness import StarterHarness
from loop_engineering.loop_state import LoopState
from loop_engineering.stateful_loop import retain_step_result
from loop_engineering.instrumented_loop import record_step
from loop_engineering.trace import EventSink, finished_event
from loop_engineering.types import (
    AgentRequest, DraftDecision, DraftResponse,
    ReflectionFeedback, StepResult, ToolCall,
)


@dataclass
class ReflectedLoopState(LoopState):
    """Keep the proposed draft and critique as part of explicit loop state."""

    initial_draft: DraftResponse | None = None
    feedback: ReflectionFeedback | None = None


def _feedback_context(state: ReflectedLoopState) -> str:
    """Return critique details; SupportAgent adds ticket and observations."""
    parts: list[str] = []
    if state.initial_draft is not None:
        parts.append("Proposed draft: " + json.dumps(asdict(state.initial_draft)))
    if state.feedback is not None:
        parts.append("Critique issues: " + json.dumps(state.feedback.issues))
    return "\n".join(parts)


def _handle_and_record(
    harness: StarterHarness,
    state: ReflectedLoopState,
    decision: ToolCall | DraftDecision,
    emit: EventSink,
) -> StepResult:
    """Apply a model proposal through the harness and record its result."""
    attempt = state.iteration + 1
    emit({"event": "step_started", "ticket_id": state.ticket.ticket_id,
          "iteration": attempt})
    started = perf_counter()
    try:
        result = harness.handle_decision(state.ticket, decision)
        retain_step_result(state, result)
    except Exception as exc:
        emit({"event": "step_raised", "ticket_id": state.ticket.ticket_id,
              "iteration": attempt, "error_type": type(exc).__name__,
              "error": str(exc)})
        raise
    emit(finished_event(state, result, (perf_counter() - started) * 1000))
    return result


def run_reflection_loop(
    harness: StarterHarness,
    state: ReflectedLoopState,
    emit: EventSink,
    *,
    max_demo_steps: int = 6,
    max_follow_up_actions: int = 2,
) -> DraftResponse:
    """Propose a draft, request one critique, optionally investigate and revise.

    The limits contain this classroom demonstration. They are not the task
    budget or reliable stopping policy that Chapter 5 will introduce.
    Returning a draft does NOT mean the result has passed verification.
    """
    if max_demo_steps < 1 or max_follow_up_actions < 0:
        raise ValueError("demonstration limits are invalid")
    emit({"event": "loop_started", "ticket_id": state.ticket.ticket_id,
          "goal": state.goal, "strategy": "reflection"})

    while True:
        if state.iteration >= max_demo_steps:
            raise RuntimeError("external demonstration guard reached before draft")
        result = record_step(harness, state, emit)
        if result.kind == "observation" and result.observation is not None:
            continue
        if result.kind == "draft" and result.draft is not None:
            state.initial_draft = result.draft
            emit({"event": "draft_proposed", "ticket_id": state.ticket.ticket_id,
                  "iteration": state.iteration})
            break
        raise RuntimeError(result.error or "Invalid initial step result")

    critique = harness.agent.request_decision(
        AgentRequest(
            ticket=state.ticket,
            prior_observations=tuple(state.observations),
        ),
        instructions=(
            "Critique the proposed draft against the evidence available. "
            "Identify unsupported claims or missing support; optionally "
            "request read-only follow-up tool actions. Return ReflectionFeedback. "
            "Your critique is feedback, not verification of correctness."
        ),
        extra_context=_feedback_context(state),
    )
    if not isinstance(critique, ReflectionFeedback):
        raise RuntimeError("expected ReflectionFeedback from the critique call")
    state.feedback = critique
    emit({"event": "critique_returned", "ticket_id": state.ticket.ticket_id,
          "issues": list(critique.issues),
          "actions": [a.name for a in critique.follow_up_actions]})
    if not critique.issues and not critique.follow_up_actions:
        emit({"event": "loop_returned", "reason": "draft_returned_without_revision",
              "ticket_id": state.ticket.ticket_id,
              "iteration": state.iteration})
        return state.initial_draft
    if not critique.issues or len(critique.follow_up_actions) > max_follow_up_actions:
        raise RuntimeError("invalid critique or demonstration follow-up limit exceeded")

    for action in critique.follow_up_actions:
        if state.iteration >= max_demo_steps:
            raise RuntimeError("external demonstration guard reached during follow-up")
        observation = _handle_and_record(harness, state, action, emit)
        if observation.kind != "observation" or observation.observation is None:
            raise RuntimeError(observation.error or "follow-up action failed")

    revision = harness.agent.request_decision(
        AgentRequest(
            ticket=state.ticket,
            prior_observations=tuple(state.observations),
        ),
        instructions=(
            "Revise the proposed draft using the critique and collected "
            "observations. Return DraftDecision, not a success judgment."
        ),
        extra_context=_feedback_context(state),
    )
    if not isinstance(revision, DraftDecision):
        raise RuntimeError("expected DraftDecision for the revision")
    if state.iteration >= max_demo_steps:
        raise RuntimeError("external demonstration guard reached before revision")
    revised = _handle_and_record(harness, state, revision, emit)
    if revised.kind != "draft" or revised.draft is None:
        raise RuntimeError(revised.error or "revised draft failed structural validation")
    emit({"event": "loop_returned", "reason": "revised_draft_returned",
          "ticket_id": state.ticket.ticket_id, "iteration": state.iteration})
    return revised.draft
