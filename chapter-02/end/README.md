# Chapter 2 end: the smallest observable loop

This is the completed Chapter 2 reference implementation. If you are starting the chapter, first run the single-step baseline in `../start/`. Return here as the manuscript adds loop capabilities.

## Setup

Use Python 3.11 or later. Open a terminal in `chapter-02/end/` (the folder containing this README and `pyproject.toml`). Create and activate a virtual environment if you use one, then install the package and test tools:

```bash
# Install the code in editable mode and the test dependencies
python -m pip install -e ".[dev]"

# Run the automated tests
python -m pytest
```

No API keys or live model calls are required. The DataBridge data and model decisions are simulated, so the examples are repeatable.

You do not need to read every test to follow the chapter. The full test suite is included to verify the complete reference implementation.

## Follow the chapter

Once the tests pass, run the examples below in order, starting with Section 2.2. Each example demonstrates a capability introduced in the chapter. After running an example, compare its output with the corresponding manuscript section before moving to the next one.

If you already ran the single-step example from `start/`, you can skip the Section 2.1 baseline here.

Run the commands in the **Command to run** column from your terminal while you are in the `end/` folder. Each example can be run independently.

| Chapter section | Script file | Command to run | Expected behavior | Manuscript reference |
|---|---|---|---|---|
| 2.1 baseline | [starter_step.py](examples/starter_step.py) | `python examples/starter_step.py` | One useful observation, then the program stops | Section 2.1 `harness.run_step()` excerpt (`examples/starter_step.py`); Listing 2.1 (`src/loop_engineering/harness.py`); Figure 2.1 |
| 2.2 naive loop | [naive_loop.py](examples/naive_loop.py) | `python examples/naive_loop.py` | Four decisions; observations reach later steps | Listing 2.2 (`src/loop_engineering/naive_loop.py`); Figure 2.2 |
| 2.3 explicit state | [stateful_loop.py](examples/stateful_loop.py) | `python examples/stateful_loop.py` | Four iterations, three retained observations, one draft | Listings 2.3–2.4 (`loop_state.py`, `stateful_loop.py`); Figure 2.3 |
| 2.4 failure gallery | [failure_gallery.py](examples/failure_gallery.py) | `python examples/failure_gallery.py` | Repeated inspection and an unsupported draft | Section 2.4 failure scenarios (no numbered listing) |
| 2.5 execution trace | [instrumented_loop.py](examples/instrumented_loop.py) | `python examples/instrumented_loop.py` | Per-step events and reasons execution ended | Listing 2.5 (`src/loop_engineering/instrumented_loop.py`) |
| 2.5 comparison | [compare_loops.py](examples/compare_loops.py) | `python examples/compare_loops.py` | The same three scenarios across three loop versions | Section 2.5 comparison table |

For Section 2.5, `instrumented_loop.py` writes JSON Lines traces and model-request records under `traces/`. The compact console output is only a summary; open the JSON Lines files to inspect individual events.

The comparison example runs nine bounded, offline executions. It prints decision counts and exit reasons, not accuracy scores. The three versions intentionally retain the same continuation policy.

## Code structure

The directory tree shows what each file is used for. The files added in `end/` let you run and compare the loop versions introduced in this chapter.

```text
end/
├── examples/
│   ├── starter_step.py             # Runs one support investigation step
│   ├── naive_loop.py              # Continues after each observation
│   ├── stateful_loop.py           # Shows the state after an investigation
│   ├── failure_gallery.py         # Demonstrates two loop failures
│   ├── instrumented_loop.py       # Runs scenarios and saves execution traces
│   ├── compare_loops.py           # Compares three loop versions
│   └── demo_support.py            # Prepared decisions and demo safety guard
├── src/
│   └── loop_engineering/
│       ├── agent.py                # Prepares context and requests a model decision
│       ├── harness.py              # Checks and handles one agent decision
│       ├── types.py                # Defines data shared between components
│       ├── naive_loop.py           # Repeats harness steps and carries observations
│       ├── loop_state.py           # Holds the goal, iterations, and observations
│       ├── stateful_loop.py        # Updates state after each harness step
│       ├── instrumented_loop.py    # Records step events during execution
│       ├── trace.py                # Builds structured trace events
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
│   ├── test_starter_harness.py     # Tests the single-step harness
│   └── test_chapter02_loops.py     # Tests loop behavior and instrumentation
├── pyproject.toml                  # Python dependencies and test settings
└── README.md                       # Setup and code navigation
```

## Suggested reading order

Start with the example for the section you're reading, then follow its imports into `src/loop_engineering/`. The table under **Follow the chapter** tells you which example to run. You can explore the shared agent, harness, tools, and data files as needed.

The original harness, agent, tools, fixtures, and starter tests are unchanged in behavior from `start/`.

## How this differs from a production search tool

The documentation tool uses a small keyword search over local Markdown files. A real application might use a BM25 index, vector search, or both. As long as the tool returns relevant passages with citation references, the agent and harness can keep the same interface.

## Important limitations

These are teaching examples, not production agents. They do not send customer replies, close tickets, repair records, or modify product state. A returned draft is not verified success.

The core loops deliberately have no task verifier, progress detector, task budget, retry or recovery policy, escalation, or persistence. The examples use an **external six-step guard** to contain the repeating scenario; the guard is not part of the loop's stopping policy. Do not connect the unbounded loops directly to a live model or consequential tools.

The scripted decisions are prepared in advance; they do not demonstrate autonomous model planning. The traces are diagnostics, not checkpoints or acceptance judgments. They contain simulated data and are not hardened for sensitive customer information. Step timings are local measurements, not live-provider benchmarks; token use and monetary cost are not measured.
