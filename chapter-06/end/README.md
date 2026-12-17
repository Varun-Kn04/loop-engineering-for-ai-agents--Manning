# Chapter 6: Humans in and around the loop

This directory contains the ending implementation of Chapter 6 of
*Loop Engineering for AI Agents*. The sibling `start/` directory contains
the Chapter 5 ending implementation, which is the starting baseline for
this chapter.

Chapter 6 extends the support agent with action-specific approval,
simulated mapping repair, human clarification, specialist handoff,
and a common entry point for manually initiated, scheduled, and
event-triggered investigations.

## Getting started

Use Python 3.11 or later. From this `end/` directory, install the
development dependencies and run the regression tests:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

The Chapter 6 tests and scripted experiments require no live model or API
key. If switching between chapter snapshots, reinstall the editable
package from the directory you intend to run.

## Chapter 6 experiments

Run these examples from this directory in chapter order.

| Section | Command | What to observe | Experiment guide |
|---|---|---|---|
| 6.2 Approval gates | `python -m examples.approval_comparison` | Approval, rejection, unavailable approval, and incomplete repair | [Guide](experiments/approval-comparison/README.md) |
| 6.3 Escalation | `python -m examples.escalation_comparison` | Clarification, contradictory recommendations, specialist handoff, and independent completion | [Guide](experiments/escalation-comparison/README.md) |
| 6.4 Triggered execution | `python -m examples.trigger_comparison` | Equivalent routine execution across initiation mechanisms and handling of human assistance | [Guide](experiments/trigger-comparison/README.md) |

The experiments use scripted model decisions, verification judgments,
and human responses to demonstrate execution control. Mapping repairs
use simulated product state. These experiments do not measure live-model
accuracy or human judgment quality.

## Implementation reading order

Paths below are relative to `src/loop_engineering/`.

| Section | Main implementation files |
|---|---|
| 6.2 Approval and repair | `approval.py`, `harness.py`, `databridge/repair.py`, `task_completion.py` |
| 6.3 Clarification and handoff | `escalation.py`, `types.py`, `loop_controller.py`, `claim_support_verification.py`, `acceptance_verification.py` |
| 6.4 Triggered execution | `triggered_execution.py` |
| Shared execution policies and state | `loop_contract.py`, `loop_state.py`, `stopping.py`, `databridge/progress_evidence.py` |

Chapter 6 regression tests are in:

- `tests/test_chapter06_approval.py`
- `tests/test_chapter06_escalation.py`
- `tests/test_chapter06_triggers.py`

The scenario fixtures are under `data/scenarios/approval/`,
`data/scenarios/clarification/`, and `data/scenarios/handoff/`.
Compare the chapter's `start/` and `end/` directories to see how
the implementation evolves.

Earlier chapter examples remain available for continuity. Refer to the
corresponding chapter READMEs for instructions.

## Important limits

The application establishes success through verification and acceptance
checks. Budget limits apply at operation boundaries; they are not hard
resource ceilings.

The examples use fictional tickets and simulated mapping repairs.
Historical product records remain unchanged. The application does not
send customer replies, modify real customer records, or close tickets.

Human responses are synchronous and scripted. An accepted specialist
handoff ends autonomous execution without establishing task completion.
The trigger entry point supports read-only investigations with optional
clarification and handoff. It does not implement a scheduler, event
transport, persistent queue, duplicate-event handling, or concurrency
coordination.

State is held in memory. Durable waiting, suspension, and resumption
are not implemented. Independent mapping repair without approval and
dynamic revocation of authority during a run are discussed conceptually.
