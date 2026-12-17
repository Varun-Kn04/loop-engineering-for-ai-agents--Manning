# Chapter 6: Starting implementation

This directory contains the starting implementation of Chapter 6 of
*Loop Engineering for AI Agents*. It uses the Chapter 5 ending
implementation as its baseline. Human approval, clarification, specialist
handoff, and triggered execution are not yet implemented in this snapshot.
The sibling `end/` directory contains the Chapter 6 ending implementation.
Earlier examples remain available for continuity.

## Getting started

Use Python 3.11 or later. From this `start/` directory, install the
development dependencies and run the regression tests:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

The automated tests and scripted experiments require no live model or API
key.

## Chapter 5 experiments

Run the examples in chapter order from this directory.

| Section | Command | Experiment guide |
|---|---|---|
| 5.1 Defining done | `python -m examples.defining_done` | [Defining done](experiments/defining-done/README.md) |
| 5.2 Acceptance | `python -m examples.acceptance_comparison` | [Acceptance comparison](experiments/acceptance-comparison/README.md) |
| 5.3 Budgets | `python -m examples.budget_comparison` | [Budget comparison](experiments/budget-comparison/README.md) |
| 5.4 Budget-only baseline | `python -m examples.futility_baseline` | [Futility detection](experiments/futility-detection/README.md) |
| 5.4 Futility comparison | `python -m examples.futility_comparison` | [Futility detection](experiments/futility-detection/README.md) |
| 5.5 Failure baseline | `python -m examples.failure_baseline` | [Failure handling](experiments/failure-handling/README.md) |
| 5.5 Recovery comparison | `python -m examples.failure_comparison` | [Failure handling](experiments/failure-handling/README.md) |

The guides describe experiment inputs, recorded outcomes, and limitations.
Scripted decisions and synthetic resource measurements demonstrate
application behavior rather than live-model performance.

## Optional live-model experiments

Install the optional OpenAI adapter dependency:

```bash
python -m pip install -e ".[openai]"
```

Configure `OPENAI_API_KEY` privately in your terminal, then run:

```bash
python -m examples.acceptance_live --model gpt-5-mini
```

See the [acceptance experiment guide](experiments/acceptance-comparison/README.md)
and [recorded live results](experiments/acceptance-comparison/live-gpt-5-mini-results.json).
Live calls may incur charges, and results may differ from the recorded
run. Never commit API credentials.

OpenAI is an example provider. The core agent and controller use the
`LanguageModel` interface rather than a vendor SDK.

## Implementation reading order

Paths below are relative to `src/loop_engineering/`.

| Section | Main implementation files |
|---|---|
| 5.1 Task specification | `task_spec.py`, `databridge/task_specs.py` |
| 5.2 Completion | `acceptance_verification.py`, `task_completion.py`, `llm/openai_acceptance.py` |
| 5.3 Resource accounting | `budget.py`, `budget_enforcement.py`, `llm/usage.py`, `llm/budgeted.py` |
| 5.3 Loop control | `loop_contract.py`, `loop_controller.py`, `loop_state.py`, `stopping.py` |
| 5.4 Progress and futility | `progress.py`, `databridge/progress_evidence.py`, `futility.py` |
| 5.5 Recovery | `failure.py`, `failure_policy.py`, `evaluation_failure.py`, `recovery_state.py`, `llm/retrying.py`, `llm/openai_errors.py` |

The Chapter 5 tests are under `tests/test_chapter05_*.py`. Read the
relevant manuscript section, run its example, and inspect the corresponding
implementation. Compare the Chapter 6 `start/` and `end/` directories
to see how the system evolves.

## Earlier experiments

| Section | Command | Experiment guide |
|---|---|---|
| 4.2 Independent verification | `python examples/chapter04_comparison.py` | [DB-001 verification](experiments/db001-verification/README.md) |
| 4.3 Citation existence | `python examples/citation_comparison.py` | [Citation existence](experiments/citation-existence/README.md) |
| 4.4 Claim support | `python -m examples.claim_support_comparison` | [Claim support](experiments/claim-support/README.md) |
| 4.5 Feedback correction | `python -m examples.feedback_correction_comparison` | [Feedback correction](experiments/feedback-correction/README.md) |
| 4.6 Verification failures | `python -m examples.verification_failure_gallery` | [Verification failures](experiments/verification-failure-gallery/README.md) |

Optional live experiments from Chapter 4:

```bash
python -m examples.claim_support_live --model gpt-5-mini
python -m examples.feedback_correction_live --version evidence-aware
```

The correction runner also supports `--version original` and
`--version improved`. See the corresponding guides for methodology.

## Important limits

The application establishes success through verification and acceptance
checks. Budget limits apply at operation boundaries; they are not hard
resource ceilings. Futility thresholds and recovery allowances can stop
work that might otherwise succeed.

The examples use fictional tickets and read-only product tools. They do
not send customer replies, modify records, or close tickets. State is held
in memory. Chapter 6 introduces human involvement and escalation;
durable execution is addressed later.
