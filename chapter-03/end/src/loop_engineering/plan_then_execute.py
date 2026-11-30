"""A small plan-then-execute strategy built around the existing harness.

The model proposes a short read-only plan once. The application then executes
those steps through the harness, retains observations, and asks for a draft.
The plan is not proof that its steps are allowed or sufficient.
"""
from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

from loop_engineering.harness import StarterHarness
from loop_engineering.loop_state import LoopState
from loop_engineering.stateful_loop import retain_step_result
from loop_engineering.trace import EventSink, finished_event
from loop_engineering.types import (
    AgentRequest, DraftDecision, DraftResponse, ModelDecision,
    PlanDecision, StepResult,
)


@dataclass
class PlannedLoopState(LoopState):
    """Keep the proposed plan and the next action alongside existing state."""

    plan: PlanDecision | None = None
    next_action_index: int = 0


def _handle_and_record(
    harness: StarterHarness,
    state: PlannedLoopState,
    decision: ModelDecision,
    emit: EventSink,
) -> StepResult:
    """Apply one already proposed decision through normal harness checks."""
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


def run_plan_then_execute(
    harness: StarterHarness,
    state: PlannedLoopState,
    emit: EventSink,
    *,
    max_demo_actions: int = 6,
) -> DraftResponse:
    """Propose an ordered investigation, execute it, then draft from evidence.

    max_demo_actions is an external teaching safeguard, not a task budget or
    a stopping policy. This demonstration has no runtime task verifier,
    replanning, or recovery; use read-only tools and a controlled test model.
    """
    if max_demo_actions < 1:
        raise ValueError("max_demo_actions must be positive")
    emit({"event": "loop_started", "ticket_id": state.ticket.ticket_id,
          "goal": state.goal, "strategy": "plan_then_execute"})
    initial_request = AgentRequest(ticket=state.ticket)
    proposal = harness.agent.request_decision(
        initial_request,
        instructions=(
            "Propose an ordered read-only investigation plan for this ticket. "
            "Return a PlanDecision containing tool actions, not a draft."
        ),
    )
    if not isinstance(proposal, PlanDecision) or not proposal.actions:
        raise ValueError("model did not return a nonempty investigation plan")
    if len(proposal.actions) > max_demo_actions:
        raise ValueError("demonstration guard: too many planned actions")
    state.plan = proposal
    emit({"event": "plan_proposed", "ticket_id": state.ticket.ticket_id,
          "actions": [{"name": a.name, "arguments": dict(a.arguments)}
                      for a in proposal.actions]})

    for step_index, action in enumerate(proposal.actions):
        result = _handle_and_record(harness, state, action, emit)
        if result.kind != "observation" or result.observation is None:
            error = result.error or "planned tool step did not return an observation"
            emit({"event": "loop_raised", "reason": "step_error",
                  "ticket_id": state.ticket.ticket_id,
                  "iteration": state.iteration, "error": error})
            raise RuntimeError(error)
        # Track completed actions; resuming a plan is not supported yet.
        state.next_action_index = step_index + 1

    # Drafting is a model call based on the evidence accumulated by the plan.
    # The harness still validates the proposed final draft's structure.
    request = AgentRequest(ticket=state.ticket,
                           prior_observations=tuple(state.observations))
    final_decision = harness.agent.request_decision(
        request,
        instructions="Draft a support reply from the collected evidence; do not call a tool.",
    )
    if not isinstance(final_decision, DraftDecision):
        raise RuntimeError("expected a draft after executing the plan")
    result = _handle_and_record(harness, state, final_decision, emit)
    if result.kind != "draft" or result.draft is None:
        error = result.error or "draft did not pass structural validation"
        emit({"event": "loop_raised", "reason": "step_error",
              "ticket_id": state.ticket.ticket_id,
              "iteration": state.iteration, "error": error})
        raise RuntimeError(error)
    emit({"event": "loop_returned", "reason": "draft_returned",
          "ticket_id": state.ticket.ticket_id, "iteration": state.iteration})
    return result.draft
