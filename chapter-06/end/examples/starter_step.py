"""Demonstrate a single support investigation step.

A scripted model requests a run inspection. The harness returns evidence,
but no loop continues the investigation or resolves the ticket.

Chapter 2, starting example.
"""

from pathlib import Path

from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.harness import StarterHarness
from loop_engineering.llm import ScriptedLanguageModel
from loop_engineering.types import AgentRequest, ToolCall


DATA_ROOT = Path(__file__).parents[1] / "data"


store = DataBridgeStore(DATA_ROOT)
ticket = store.load_ticket("DB-001")


# Use a scripted decision to keep the example repeatable.
model = ScriptedLanguageModel(
    [ToolCall("inspect_sync_run", {"run_id": ticket.sync_run_id})]
)


agent = SupportAgent(model)


# The harness validates proposals before executing read-only tools.
harness = StarterHarness(
    agent,
    DataBridgeTools(store),
)


print("DB-001 starter harness")
print()
print("Customer request:")
print(f"  {ticket.customer_request}")
print()
print("Scripted model proposes:")
print(f'  inspect_sync_run(run_id="{ticket.sync_run_id}")')


# Execute one step without a continuation loop.
result = harness.run_step(
    AgentRequest(ticket=ticket)
)


# Fail explicitly if the expected observation is missing.
if result.observation is None:
    raise RuntimeError(
        result.error or "Expected an observation"
    )

data = result.observation.data


print()
print("Observation:")
print(f"  Run:       {data['run_id']}")
print(f"  Outcome:   {data['outcome']}")
print(f"  Processed: {data['processed']}")
print(f"  Succeeded: {data['succeeded']}")
print(f"  Failed:    {data['failed']}")


# The counts establish what happened, not why the records failed.
print()
print("The harness returned after one step.")
print(
    "The customer asked why two records failed, "
    "so the task is still unresolved."
)
