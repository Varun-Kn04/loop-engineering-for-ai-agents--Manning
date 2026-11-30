"""Test the loop behavior introduced throughout Chapter 2.

These tests check that the naive, stateful, and instrumented loops
carry observations forward, update state, and handle returned drafts
and errors as expected.

They also reproduce the runaway-loop and premature-victory failures,
check execution traces, and compare behavior across loop versions.

The tests use prepared model decisions and simulated DataBridge data.
They do not evaluate a live model or add a task verifier to the loop.
"""
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "examples"))
from demo_support import (  # noqa: E402
    DATA_ROOT, DemoHarness, DemoStopped, investigation_decisions,
    make_demo, prepared_reply,
)
from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.instrumented_loop import run_instrumented_loop
from loop_engineering.llm import LanguageModel, ScriptedLanguageModel
from loop_engineering.loop_state import LoopState
from loop_engineering.naive_loop import run_until_draft
from loop_engineering.stateful_loop import run_stateful_loop, take_step
from loop_engineering.types import AgentRequest, ModelRequest, ToolCall


def execute(version, harness, ticket, state=None, events=None):
    """Run a selected loop version using the supplied test setup."""
    if version == "naive":
        return run_until_draft(harness, ticket)
    if state is None:
        state = LoopState(ticket)
    if version == "stateful":
        return run_stateful_loop(harness, state)
    return run_instrumented_loop(harness, state, events.append)


@pytest.mark.parametrize("version", ["naive", "stateful", "instrumented"])
def test_investigation_preserves_evidence_and_returns_prepared_draft(version):
    harness, model, ticket = make_demo()
    state, events = LoopState(ticket), []
    draft = execute(version, harness, ticket, state, events)
    assert draft == prepared_reply()
    assert len(model.requests) == 4
    assert [len(x.prior_observations) for x in harness.inputs] == [0, 1, 2, 3]
    assert "r009" not in model.requests[0].input_text
    assert "r009" not in model.requests[1].input_text
    assert '"record_id": "r009"' in model.requests[2].input_text
    assert "not-a-date" in model.requests[2].input_text
    assert "source-data-requirements#signup-date" in model.requests[3].input_text
    assert all(ticket.customer_request in x.input_text for x in model.requests)
    assert set(asdict(draft)) == {"category", "customer_reply", "citations"}


@pytest.mark.parametrize("version", ["naive", "stateful", "instrumented"])
def test_single_decision_script_exhausts_instead_of_creating_a_next_action(version):
    harness, model, ticket = make_demo("one_decision")
    with pytest.raises(RuntimeError, match="No scripted model decision remains"):
        execute(version, harness, ticket, LoopState(ticket), [])
    assert len(model.requests) == 2
    assert [r.kind for r in harness.results] == ["observation", "error"]


@pytest.mark.parametrize("version", ["naive", "stateful", "instrumented"])
def test_repetition_is_ended_only_by_external_demo_guard(version):
    harness, model, ticket = make_demo("repeat")
    state = LoopState(ticket)
    with pytest.raises(DemoStopped, match="before model decision 7"):
        execute(version, harness, ticket, state, [])
    assert len(model.requests) == 6
    assert len(harness.results) == 6
    observations = [r.observation for r in harness.results]
    assert all(x == observations[0] for x in observations)
    assert [len(x.prior_observations) for x in harness.inputs] == list(range(6))
    if version != "naive":
        assert state.iteration == 6
        assert len(state.observations) == 6
        assert state.last_result.kind == "observation"


@pytest.mark.parametrize("version", ["naive", "stateful", "instrumented"])
def test_unsupported_diagnosis_with_real_retrieved_citation_is_returned(version):
    harness, model, ticket = make_demo("premature")
    draft = execute(version, harness, ticket, LoopState(ticket), [])
    assert len(model.requests) == 3
    assert draft.category == "MAPPING_CONFIGURATION"
    refs = {m["citation"] for m in harness.results[1].observation.data["matches"]}
    assert draft.citations[0] in refs
    # Check the diagnosis against the known product records.
    # This check belongs to the test, not the agent's loop.
    run = json.loads((DATA_ROOT / "product/run_001.json").read_text())
    assert run["mapping"]["status"] == "VALID"
    failed = [r for r in run["records"] if r["status"] == "FAILED"]
    assert [r["failure"]["type"] for r in failed] == ["INVALID_VALUE"] * 2
    assert all(r.observation.source != "inspect_rejected_records"
               for r in harness.results if r.observation is not None)


@pytest.mark.parametrize("version", ["naive", "stateful", "instrumented"])
def test_prohibited_action_remains_prohibited_and_is_not_retried(version):
    harness, model, ticket = make_demo("prohibited")
    with pytest.raises(RuntimeError, match="tool is not permitted: rerun_sync"):
        execute(version, harness, ticket, LoopState(ticket), [])
    assert len(model.requests) == 1
    assert harness.results[0].kind == "error"


def test_step_updates_only_completed_invocations_and_retains_draft():
    harness, model, ticket = make_demo()
    state = LoopState(ticket)
    expected = [(1, 1), (2, 2), (3, 3), (4, 3)]
    for counts in expected:
        result = take_step(harness, state)
        assert (state.iteration, len(state.observations)) == counts
        assert state.last_result is result
        assert state.goal == ticket.customer_request
    assert state.last_result.draft == prepared_reply()


def test_observation_lists_are_separate_for_each_task():
    harness, _, ticket = make_demo()
    first, second = LoopState(ticket), LoopState(ticket)
    take_step(harness, first)
    assert len(first.observations) == 1
    assert second.observations == []


def test_no_decision_requested_after_draft_is_returned():
    harness, _, ticket = make_demo()
    model = ScriptedLanguageModel(investigation_decisions() + [
        ToolCall("rerun_sync", {"run_id": "run_001"})
    ])
    harness.agent = SupportAgent(model)
    run_stateful_loop(harness, LoopState(ticket))
    assert len(model.requests) == 4


def test_instrumentation_keeps_full_results_and_nonnegative_step_timings():
    harness, _, ticket = make_demo()
    events = []
    state = LoopState(ticket)
    run_instrumented_loop(harness, state, events.append)
    finished = [e for e in events if e["event"] == "step_finished"]
    assert len(finished) == 4
    assert [e["observation_count"] for e in finished] == [1, 2, 3, 3]
    assert all(e["elapsed_ms"] >= 0 for e in finished)
    assert finished[0]["arguments"] == {"run_id": "run_001"}
    assert finished[0]["observation"]["data"]["failed"] == 2
    assert finished[-1]["draft"]["category"] == "SOURCE_DATA"
    assert events[-1]["reason"] == "draft_returned"
    assert all("SUCCESS" not in json.dumps(e) for e in events)
    json.dumps(events)


def test_external_stop_is_not_miscounted_as_an_extra_completed_step():
    harness, model, ticket = make_demo("repeat")
    state, events = LoopState(ticket), []
    with pytest.raises(DemoStopped):
        run_instrumented_loop(harness, state, events.append)
    assert state.iteration == len(model.requests) == 6
    assert events[-2]["event"] == "step_started"
    assert events[-2]["iteration"] == 7
    assert events[-1]["event"] == "step_raised"
    assert events[-1]["error_type"] == "DemoStopped"
    assert not any(e["event"] == "loop_returned" for e in events)


def test_expected_model_failure_is_a_step_error_not_a_tool_call():
    harness, _, ticket = make_demo("one_decision")
    state, events = LoopState(ticket), []
    with pytest.raises(RuntimeError, match="No scripted"):
        run_instrumented_loop(harness, state, events.append)
    assert state.iteration == 2
    assert state.last_result.kind == "error"
    finished = [e for e in events if e["event"] == "step_finished"]
    assert finished[-1]["operation"] is None
    assert events[-1]["reason"] == "step_error"


def test_programming_error_is_logged_and_rethrown_not_retried():
    class BrokenModel(LanguageModel):
        def decide(self, request: ModelRequest):
            raise TypeError("adapter bug")
    store = DataBridgeStore(DATA_ROOT)
    harness = DemoHarness(SupportAgent(BrokenModel()), DataBridgeTools(store))
    state = LoopState(store.load_ticket("DB-001"))
    events = []
    with pytest.raises(TypeError, match="adapter bug"):
        run_instrumented_loop(harness, state, events.append)
    assert state.iteration == 0
    assert events[-1]["event"] == "step_raised"
    assert events[-1]["error_type"] == "TypeError"


def test_trace_sink_failure_is_not_silently_ignored():
    harness, model, ticket = make_demo()
    def broken_sink(event):
        raise OSError("log unavailable")
    with pytest.raises(OSError, match="log unavailable"):
        run_instrumented_loop(harness, LoopState(ticket), broken_sink)
    assert len(model.requests) == 0


def test_product_data_remains_unchanged_by_all_demonstrations():
    def fingerprints():
        return {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in DATA_ROOT.rglob("*") if p.is_file()}
    before = fingerprints()
    for scenario in ("investigation", "repeat", "premature"):
        harness, _, ticket = make_demo(scenario)
        try:
            run_instrumented_loop(harness, LoopState(ticket), [].append)
        except DemoStopped:
            pass
    assert fingerprints() == before


def test_state_and_naive_policy_have_identical_decisions_and_observations():
    states = []
    for version in ("naive", "stateful", "instrumented"):
        harness, model, ticket = make_demo()
        draft = execute(version, harness, ticket, LoopState(ticket), [])
        states.append(([asdict(x) for x in harness.results],
                       [asdict(x) for x in model.requests], asdict(draft)))
    assert states[0] == states[1] == states[2]


@pytest.mark.parametrize("scenario", ["investigation", "repeat", "premature"])
def test_all_loop_versions_preserve_requests_results_and_outcomes(scenario):
    """Compare the full execution for each scenario, not only step counts."""
    executions = []
    for version in ("naive", "stateful", "instrumented"):
        harness, model, ticket = make_demo(scenario)
        state = LoopState(ticket)
        events = []
        try:
            draft = execute(version, harness, ticket, state, events)
        except DemoStopped:
            assert scenario == "repeat"
            outcome = {"reason": "external_guard", "draft": None}
        else:
            assert scenario != "repeat"
            outcome = {"reason": "draft_returned", "draft": asdict(draft)}

        executions.append({
            "requests": [asdict(request) for request in model.requests],
            "steps": [asdict(result) for result in harness.results],
            "outcome": outcome,
        })

    assert executions[0] == executions[1] == executions[2]


def test_documentation_search_cannot_see_example_script_or_answer_key():
    store = DataBridgeStore(DATA_ROOT)
    result = DataBridgeTools(store).search_documentation(query="SOURCE_DATA r009 r010")
    assert result.data["matches"] == []


def test_goal_is_derived_from_ticket_not_stored_separately():
    from dataclasses import replace

    _, _, ticket = make_demo()
    state = LoopState(ticket)
    assert state.goal == ticket.customer_request

    revised_ticket = replace(ticket, customer_request="Explain a different sync run")
    state.ticket = revised_ticket
    assert state.goal == revised_ticket.customer_request
    assert "goal" not in vars(state)


def test_returned_step_error_updates_state_without_adding_observation():
    harness, _, ticket = make_demo("prohibited")
    state = LoopState(ticket)

    result = take_step(harness, state)

    assert result.kind == "error"
    assert "tool is not permitted: rerun_sync" in result.error
    assert state.iteration == 1
    assert state.last_result is result
    assert state.observations == []


def test_comparison_example_runs_nine_bounded_executions():
    from compare_loops import SCENARIOS, VERSIONS, compare_one

    expected = {
        "investigation": (4, "draft_returned"),
        "repeat": (6, "external_guard"),
        "premature": (3, "draft_returned"),
    }
    assert len(SCENARIOS) * len(VERSIONS) == 9
    for scenario, _ in SCENARIOS:
        for version in VERSIONS:
            assert compare_one(scenario, version) == expected[scenario]
