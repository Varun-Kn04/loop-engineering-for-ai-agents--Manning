"""Test the behavior of the single-step support harness.

These tests check that the harness handles one model decision,
executes permitted tools, validates arguments and draft responses,
and returns errors when a step cannot be completed.

They also check that the harness respects customer boundaries
and does not automatically continue after returning an observation.

These are tests of individual steps, not tests of a complete
support investigation or the correctness of a final answer.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.harness import StarterHarness
from loop_engineering.llm import LanguageModel, ScriptedLanguageModel
from loop_engineering.types import (
    AgentRequest,
    DraftDecision,
    DraftResponse,
    ModelRequest,
    ToolCall,
)

DATA_ROOT = Path(__file__).parents[1] / "data"


def make_harness(*decisions):
    """Build a fresh harness with prepared model decisions for each test."""
    store = DataBridgeStore(DATA_ROOT)
    model = ScriptedLanguageModel(decisions)
    agent = SupportAgent(model)
    harness = StarterHarness(agent, DataBridgeTools(store))
    ticket = store.load_ticket("DB-001")
    return harness, model, ticket


def test_first_step_inspects_run_and_returns_control() -> None:
    harness, model, ticket = make_harness(
        ToolCall("inspect_sync_run", {"run_id": "run_001"}),
        ToolCall("inspect_rejected_records", {"run_id": "run_001"}),
    )

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.kind == "observation"
    assert result.observation is not None
    assert result.observation.source == "inspect_sync_run"
    assert result.observation.data == {
        "run_id": "run_001",
        "outcome": "PARTIAL",
        "processed": 10,
        "succeeded": 8,
        "failed": 2,
    }
    assert len(model.requests) == 1


def test_agent_converts_ticket_to_generic_model_request() -> None:
    harness, model, ticket = make_harness(
        ToolCall("inspect_sync_run", {"run_id": "run_001"})
    )

    harness.run_step(AgentRequest(ticket=ticket))

    request = model.requests[0]
    assert isinstance(request, ModelRequest)
    assert "DB-001" in request.input_text
    assert "run_001" in request.input_text
    assert "eight arrived" in request.input_text


def test_rejected_record_inspection_returns_the_two_failures() -> None:
    harness, _, ticket = make_harness(
        ToolCall("inspect_rejected_records", {"run_id": "run_001"})
    )

    result = harness.run_step(AgentRequest(ticket=ticket))

    records = result.observation.data["rejected_records"]
    assert [record["record_id"] for record in records] == ["r009", "r010"]
    assert [record["fields"]["signup_date"] for record in records] == [
        "unknown",
        "not-a-date",
    ]


def test_documentation_search_returns_stable_citation_references() -> None:
    harness, _, ticket = make_harness(
        ToolCall(
            "search_documentation",
            {"query": "signup_date invalid rejected"},
        )
    )

    result = harness.run_step(AgentRequest(ticket=ticket))

    matches = result.observation.data["matches"]
    citations = {match["citation"] for match in matches}
    assert "source-data-requirements#signup-date" in citations


def test_documentation_search_does_not_expose_golden_reference() -> None:
    harness, _, ticket = make_harness(
        ToolCall(
            "search_documentation",
            {"query": "SOURCE_DATA r009 r010"},
        )
    )

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.observation.data["matches"] == []


def test_prohibited_tool_returns_explicit_error() -> None:
    harness, _, ticket = make_harness(
        ToolCall("rerun_sync", {"run_id": "run_001"})
    )

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.kind == "error"
    assert result.error == "tool is not permitted: rerun_sync"


def test_invalid_tool_arguments_return_explicit_error() -> None:
    harness, _, ticket = make_harness(ToolCall("inspect_sync_run", {}))

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.kind == "error"
    assert result.error == "run_id must be a non-empty string"


def test_run_id_rejects_path_characters_before_store_access() -> None:
    harness, _, ticket = make_harness(
        ToolCall("inspect_sync_run", {"run_id": "../run_001"})
    )

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.kind == "error"
    assert result.error == "run_id contains invalid characters"


def test_unexpected_tool_arguments_return_explicit_error() -> None:
    harness, _, ticket = make_harness(
        ToolCall(
            "inspect_sync_run",
            {"run_id": "run_001", "force": True},
        )
    )

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.kind == "error"
    assert result.error == "unexpected tool argument(s): force"


def test_unknown_run_returns_explicit_error() -> None:
    harness, _, ticket = make_harness(
        ToolCall("inspect_sync_run", {"run_id": "run_missing"})
    )

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.kind == "error"
    assert result.error == "unknown run_id: run_missing"


def test_valid_draft_passes_only_structural_check() -> None:
    harness, _, ticket = make_harness(
        DraftDecision(
            DraftResponse(
                category="UNDETERMINED",
                customer_reply=(
                    "I need more evidence before I can explain the failures."
                ),
                citations=("source-data-requirements#signup-date",),
            )
        )
    )

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.kind == "draft"
    assert result.draft.citations == (
        "source-data-requirements#signup-date",
    )


def test_invalid_draft_category_is_rejected() -> None:
    harness, _, ticket = make_harness(
        DraftDecision(
            DraftResponse(
                category="OTHER",
                customer_reply="A structurally invalid draft",
            )
        )
    )

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.kind == "error"
    assert result.error == "invalid category: OTHER"


def test_customer_scope_is_enforced(monkeypatch) -> None:
    store = DataBridgeStore(DATA_ROOT)
    monkeypatch.setattr(
        store,
        "load_run",
        lambda run_id: {
            "run_id": run_id,
            "customer_scope": "another_customer",
        },
    )
    model = ScriptedLanguageModel(
        [ToolCall("inspect_sync_run", {"run_id": "run_001"})]
    )
    agent = SupportAgent(model)
    harness = StarterHarness(agent, DataBridgeTools(store))
    ticket = store.load_ticket("DB-001")

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.kind == "error"
    assert result.error == "run is outside the trusted customer scope"


def test_expected_model_error_becomes_step_error() -> None:
    harness, _, ticket = make_harness()

    result = harness.run_step(AgentRequest(ticket=ticket))

    assert result.kind == "error"
    assert result.error == "model error: No scripted model decision remains"


def test_programming_error_is_not_hidden_as_model_error() -> None:
    class BrokenModel(LanguageModel):
        def decide(self, request: ModelRequest):
            raise TypeError("bug in adapter")

    store = DataBridgeStore(DATA_ROOT)
    agent = SupportAgent(BrokenModel())
    harness = StarterHarness(agent, DataBridgeTools(store))
    ticket = store.load_ticket("DB-001")

    with pytest.raises(TypeError, match="bug in adapter"):
        harness.run_step(AgentRequest(ticket=ticket))
