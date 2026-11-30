"""Test model-request construction introduced in Chapter 3.

Different loop architectures need different instructions and context,
but they should use the same model interface.

These tests check that reason-act preserves its Chapter 2 behavior,
planning uses the shared request method, and reflection includes
the proposed draft alongside earlier observations.

A scripted model captures each request so we can verify what
information the agent sends without calling a live LLM.
"""

from loop_engineering.agent import SupportAgent
from loop_engineering.llm import ScriptedLanguageModel
from loop_engineering.types import (
    AgentRequest, Observation, PlanDecision, ReflectionFeedback,
    Ticket, ToolCall,
)


def request():
    return AgentRequest(
        ticket=Ticket(
            ticket_id="DB-test", customer_scope="customer_acme",
            customer_request="Explain failed records", sync_run_id="run_test",
        ),
        prior_observations=(
            Observation(source="inspect_sync_run", data={"failed": 2}),
        ),
    )


def test_reason_act_keeps_chapter_two_request_structure():
    decision = ToolCall("inspect_rejected_records", {"run_id": "run_test"})
    model = ScriptedLanguageModel([decision])
    agent = SupportAgent(model)
    assert agent.decide(request()) == decision
    sent = model.requests[0]
    assert sent.input_text == agent.context_text(request())
    assert sent.instructions == (
        "Choose one next step for this support ticket: request one "
        "read-only tool action or propose a draft response."
    )


def test_planning_uses_shared_agent_request_method():
    plan = PlanDecision((ToolCall("inspect_sync_run", {"run_id": "run_test"}),))
    model = ScriptedLanguageModel([plan])
    agent = SupportAgent(model)
    assert agent.request_decision(request(), instructions="Plan first.") == plan
    assert model.requests[0].instructions == "Plan first."
    assert model.requests[0].input_text == agent.context_text(request())


def test_critique_context_is_added_after_observations():
    feedback = ReflectionFeedback(issues=("Check source data",))
    model = ScriptedLanguageModel([feedback])
    agent = SupportAgent(model)
    context = 'Proposed draft: {"category": "UNDETERMINED"}'
    assert agent.request_decision(
        request(), instructions="Critique the proposed draft",
        extra_context=context,
    ) == feedback
    sent = model.requests[0]
    assert sent.instructions == "Critique the proposed draft"
    assert sent.input_text == agent.context_text(request()) + "\n" + context
