# Chapter 3 end: loop architectures

Chapter 3 builds on the Chapter 2 support-desk agent. The `start/` folder
preserves the Chapter 2 end state; this `end/` folder adds examples of
reason-act, plan-then-execute, reflection, and an architecture mismatch.

The examples use simulated DataBridge tickets, read-only tools, and
deterministic test models. They are designed to make architectural
differences observable, not to demonstrate live-LLM performance.

## Setup

Use Python 3.11 or later. Open a terminal in the folder containing this README and `pyproject.toml`. Create and
activate a virtual environment if you use one, then run:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

No API key or live model connection is required. You do not need to read
every test to follow the chapter; the tests are provided to check the
reference implementation.

## Follow the chapter

Run the commands below from the `end/` folder. Each example can be run
independently. Start with the example for the section you are reading,
then compare its output with the manuscript.

| Chapter section | Example | Command to run | What to observe |
|---|---|---|---|
| 3.1 Reason-act | [reason_act.py](examples/reason_act.py) | `python examples/reason_act.py` | DB-002 starts with the same request and initial observation, but later evidence leads to different documentation searches. |
| 3.2 Plan-then-execute | [plan_then_execute.py](examples/plan_then_execute.py) | `python examples/plan_then_execute.py` | On DB-003, the two strategies gather the same evidence and produce the same draft; the upfront plan uses fewer model calls in this controlled case. |
| 3.3 Reflection | [reflection.py](examples/reflection.py) | `python examples/reflection.py` | Critique can correct a premature draft, add overhead to a supported draft, or miss an unsupported claim. |
| 3.6 Architecture mismatch | [architecture_mismatch.py](examples/architecture_mismatch.py) | `python examples/architecture_mismatch.py` | A fixed plan works for one DB-002 variant but misses required documentation for another. |

Sections 3.4 and 3.5 use these comparisons to discuss architecture choice,
execution cost, and context carried into model requests; they do not require
separate scripts.

All four examples use hand-coded, deterministic model decisions. Model-call
counts and context-character counts are properties of these runs, not
measurements of live-provider cost, token use, accuracy, or latency.
Offline reference checks are applied after execution. The loops do not
use those checks to decide whether a draft is acceptable.

## Code structure

The Chapter 2 examples and tests remain available. The main files introduced
or extended for Chapter 3 are:

```text
end/
├── examples/
│   ├── reason_act.py                 # Selects actions after observing DB-002
│   ├── plan_then_execute.py          # Compares two strategies on DB-003
│   ├── reflection.py                 # Shows useful, unnecessary, and missed critique
│   └── architecture_mismatch.py      # Shows a fixed plan missing evidence
├── src/loop_engineering/
│   ├── plan_then_execute.py          # Executes an upfront plan through the harness
│   ├── reflection_loop.py            # Adds one critique and possible revision
│   ├── agent.py                      # Builds shared model requests
│   ├── harness.py                    # Checks actions and drafts from both strategies
│   ├── stateful_loop.py              # Retains observations in loop state
│   └── types.py                      # Defines plan and reflection decision types
├── data/scenarios/
│   ├── source_data/                  # DB-002 invalid source values
│   ├── mapping/                      # DB-002 missing destination mapping
│   └── planning/                     # DB-003 partial synchronization
├── tests/
│   ├── test_agent_model_requests.py
│   ├── test_reason_act_example.py
│   ├── test_plan_then_execute_example.py
│   ├── test_reflection_example.py
│   └── test_architecture_mismatch_example.py
├── pyproject.toml
└── README.md
```

The `data/scenarios/` folders contain local tickets, simulated product
records, and documentation. No external DataBridge service is involved.
`SupportAgent.request_decision()` shares request construction across
strategies, while `LanguageModel` remains provider-independent. Tool and
draft proposals still pass through `StarterHarness` checks.

## Suggested reading order

Read the relevant manuscript section, run its example, and inspect the
corresponding loop implementation under `src/loop_engineering/`. The
tests show which behaviors the repository protects, but understanding
every assertion is not required to follow the examples.

You can compare `chapter-03/start/` with `chapter-03/end/` to see what
this chapter adds to the existing agent.

## Important limitations

These are controlled teaching experiments, not production agents. The
strategies do not send customer replies, modify records, or close tickets.
Returning a draft does not establish that the support issue is resolved.

Plan-then-execute follows a fixed upfront action list and does not replan.
Reflection performs a limited critique-and-revision pass; model critique
is not independent verification. The demonstrated architecture mismatch
does not imply that every planning strategy has the same weakness.

The loops still lack an independent runtime task verifier, progress or
futility detection, a task-level stopping budget, recovery policy,
human escalation, and durable persistence. Any external step or action
guard used by a demonstration is a safety limit for the experiment,
not the loop's own task-completion policy.
