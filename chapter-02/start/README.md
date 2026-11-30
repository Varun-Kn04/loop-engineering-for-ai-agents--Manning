# Chapter 2 start: one useful step, then stop

This directory is the runnable starting point for Chapter 2.

The customer asks:

> In sync run `run_001`, I expected ten records, but only eight arrived. Why?

The starting system can investigate **one step at a time**. It can inspect the
run, inspect rejected records, search product documentation, or check the
basic structure of a draft. After that one step, the harness returns control.

It does **not** yet decide what to do next.

## Get the code

Open a terminal in the `chapter-02/start/` folder of the book's code repository. All commands below run from this folder.

## Development environment

You can use any Python IDE or code editor, such as VS Code or PyCharm, to work through the examples in this chapter. The instructions use terminal commands, which you can run from your IDE's integrated terminal or a separate terminal window.

The examples require Python 3.11 or later. No API keys or access to a live language model are needed.

Open the `chapter-02/start/` folder in your editor and follow the setup instructions below.

## Start here

Use Python 3.11 or later. From the `start/` folder containing this README and `pyproject.toml`, create and activate a virtual environment if you use one.

> **NOTE** You do not need to understand every file before running the example. No API key or network connection to a model is required.

Install the package and test tools:

```bash
python -m pip install -e ".[dev]"
```

Run the example:

```bash
python examples/starter_step.py
```

You should see `inspect_sync_run` proposed, the run summary reporting eight successes and two failures, and a message that the customer's question is still unresolved. This is expected, not an error.

**Connecting the code to the manuscript**

`starter_step.py` is the program you run. It calls `StarterHarness.run_step()`, which is implemented in `src/loop_engineering/harness.py` and shown in Listing 2.1.

Open `harness.py` and find `run_step()`. Notice that it requests one model decision, handles the result, and returns control to the caller. It does not automatically start another step.

Then run the tests to check the starter harness:

```bash
python -m pytest
```

You do not need to read every test to follow the chapter. The full test suite is included to verify the complete reference implementation.

## The flow to understand

```text
Support ticket
  → Agent prepares context (SupportAgent)
  → Model proposes an action (ScriptedLanguageModel)
  → Harness validates and executes (StarterHarness)
  → DataBridge tool returns an observation (DataBridgeTools)
  → Result returns to the caller (starter_step.py)
  → STOP
```

In this example, `SupportAgent` prepares the context, `ScriptedLanguageModel` proposes the action, and `StarterHarness` validates and executes it using a DataBridge tool.

The important idea is simple: **the harness can complete one valid step, but
it does not continue the task on its own.**

## Code structure

The directory tree below shows what each file is used for:

```text
start/
├── examples/
│   └── starter_step.py             # Runs one support investigation step
├── src/
│   └── loop_engineering/
│       ├── agent.py                # Prepares context and requests a model decision
│       ├── harness.py              # Checks and handles one agent decision
│       ├── types.py                # Defines data shared between components
│       ├── llm/
│       │   ├── base.py             # Defines the common model interface
│       │   └── fake.py             # Returns prepared model decisions for tests
│       └── databridge/
│           ├── store.py            # Loads simulated DataBridge data
│           └── tools.py            # Implements read-only investigation tools
├── data/
│   ├── tickets/
│   │   └── DB-001.json             # Customer support request
│   ├── product/
│   │   └── run_001.json            # Simulated synchronization records
│   └── docs/
│       ├── source-data-requirements.md    # Source field requirements
│       └── sync-behavior-and-outcomes.md  # Sync outcomes and behavior
├── tests/
│   └── test_starter_harness.py     # Tests the single-step harness
├── pyproject.toml                  # Python dependencies and test settings
└── README.md                       # Setup and code navigation
```

You don't need to understand every file before running the example. Start with `starter_step.py` and follow the components it calls as you work through the chapter.

## Suggested reading order

After running the example, begin with `examples/starter_step.py`, then explore `src/loop_engineering/agent.py`, `src/loop_engineering/harness.py`, and `src/loop_engineering/databridge/tools.py`. The other files support these components and can be explored as needed.

## What is deliberately missing

There is no loop controller, task verifier, retry policy, budget, escalation,
persistence, or multi-agent coordination yet.

Chapter 2 starts by adding the missing responsibility: after receiving an
observation, how should the application decide what happens next?

The completed examples are in `../end/`. As you work through Sections 2.2–2.5,
run the corresponding examples there to see how the loop evolves. The `end/`
README explains which example to run for each section.
