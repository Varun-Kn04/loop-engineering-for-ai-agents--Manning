# Approval comparison

Chapter 6, Section 6.2.

## Objective

Examine whether action-specific approval controls repair execution and whether independent repair verification prevents false completion.

## Run the experiment

From the Chapter 6 `end/` directory, after installing the package:

```bash
python -m examples.approval_comparison
```

No API key is required.

## Controlled conditions

The DB-002 approval fixture requests correction of the missing signup_date mapping and synchronization of both rejected records. Each scenario uses a fresh simulation and a three-iteration budget. The partial-repair scenario introduces an invalid source date for r201. Model decisions and human responses are scripted.

## Recorded results

| Scenario | Repair executed | Records synchronized | Repair check | Terminal state | Iterations | Maker/claim/acceptance calls |
| --- | --- | --- | --- | --- | --- | --- |
| approved | Yes | 2 | PASS | SUCCESS | 3 | 3/1/1 |
| rejected | No | 0 | NOT_RUN | FAILED | 2 | 2/0/0 |
| unavailable | No | 0 | NOT_RUN | FAILED | 2 | 2/0/0 |
| approved_partial_repair | Yes | 1 | FAIL | BUDGET_EXHAUSTED | 3 | 3/0/0 |

The partial repair establishes a valid mapping, but r201 fails DATA_VALIDATION and r202 succeeds. The deterministic repair check rejects the draft before either model-based checker runs. Rejected and unavailable approval both stop with FAILED; the recorded approval decision distinguishes them. The partial repair exhausts the iteration budget.

See [results.json](results.json) for the structured record. These values
are transcribed from recorded local runs, not raw machine-generated output.
The experiment was introduced in commit `70014ea`; final regression
and experiment reruns were reported on December 15, 2026.

## Limitations

The repair is simulated; no external synchronization service or real human approval is exercised. These results demonstrate application control behavior, not
live-model reliability or human judgment quality.
