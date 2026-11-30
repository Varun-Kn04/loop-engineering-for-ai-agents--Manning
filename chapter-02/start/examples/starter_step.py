"""
Chapter 2 starting point: one useful support step, then stop.

This file shows the support system before Chapter 2 adds an execution loop.

The customer asks why only eight of ten records arrived in sync run
`run_001`. The support agent is allowed to make one model decision.
For this example, the scripted model chooses to inspect that sync run.

The flow is:

    Support ticket
      → Agent prepares context (SupportAgent)
      → Model proposes an action (ScriptedLanguageModel)
      → Harness validates and executes (StarterHarness)
      → DataBridge tool returns an observation (DataBridgeTools)
      → Result returns to the caller (starter_step.py)
      → STOP

The important limitation is what does not happen next.

The system does not automatically ask the model for another decision.
It does not inspect the failed records, search the documentation, or
draft the final customer reply. After one useful step, it stops.

That is the problem Chapter 2 will address: how should the application
continue from one observation to the next until the task is finished?

This example uses a ScriptedLanguageModel instead of a live LLM. A live
model could make different decisions on different runs. The scripted
model simply returns an action we prepared in advance, which keeps this
first example predictable and easy to follow.
"""

from pathlib import Path

from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.harness import StarterHarness
from loop_engineering.llm import ScriptedLanguageModel
from loop_engineering.types import AgentRequest, ToolCall


# All simulated DataBridge data for this example lives under data/.
DATA_ROOT = Path(__file__).parents[1] / "data"


# Load the support ticket the agent will work on.
store = DataBridgeStore(DATA_ROOT)
ticket = store.load_ticket("DB-001")


# For this first example, use a scripted model instead of a live LLM.
#
# A real LLM would decide what action to take from the ticket.
# This scripted version simply returns the action we give it in advance.
#
# That keeps the example predictable so we can focus on how the agent
# and harness work.
model = ScriptedLanguageModel(
    [ToolCall("inspect_sync_run", {"run_id": ticket.sync_run_id})]
)


# The agent prepares the ticket for the model and asks for one decision.
agent = SupportAgent(model)


# The harness controls what that model decision is allowed to do.
# DataBridgeTools provides the read-only operations available here.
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


# Run one support step.
#
# The model proposes one action, the harness validates and executes it,
# and the resulting observation is returned to this program.
#
# Nothing here decides what should happen after that observation yet.
result = harness.run_step(
    AgentRequest(ticket=ticket)
)


# This example expects the one step to return an observation.
# If it did not, fail clearly instead of continuing with missing data.
if result.observation is None:
    raise RuntimeError(
        result.error or "Expected an observation"
    )

data = result.observation.data


# Show the evidence discovered by this one step.
print()
print("Observation:")
print(f"  Run:       {data['run_id']}")
print(f"  Outcome:   {data['outcome']}")
print(f"  Processed: {data['processed']}")
print(f"  Succeeded: {data['succeeded']}")
print(f"  Failed:    {data['failed']}")


# The step was useful, but the customer's question is not answered yet.
# We know that two records failed, but we still do not know why.
print()
print("The harness returned after one step.")
print(
    "The customer asked why two records failed, "
    "so the task is still unresolved."
)
