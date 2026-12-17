# Escalation comparison

Chapter 6, Section 6.3.

## Objective

Examine continuation after clarification, rejection of a contradictory recommendation, and transfer of unresolved work to a specialist.

## Run the experiment

From the Chapter 6 `end/` directory, after installing the package:

```bash
python -m examples.escalation_comparison
```

No API key is required.

## Controlled conditions

Use the DB-002 clarification fixture, DB-004 handoff fixture with missing diagnostics, and ordinary DB-002 mapping explanation for independent completion. Each run has a three-iteration budget and scripted model decisions, verification judgments, and human responses.

## Recorded results

| Scenario | Terminal state | Iterations | Clarification requests | Handoff requests | Completion verified | Maker/claim/acceptance calls |
| --- | --- | --- | --- | --- | --- | --- |
| Clarification supplied | SUCCESS | 3 | 1 | 0 | Yes | 3/1/1 |
| Clarification unavailable | FAILED | 2 | 1 | 0 | No | 2/0/0 |
| Recommendation contradicts clarification | BUDGET_EXHAUSTED | 3 | 1 | 0 | No | 3/1/0 |
| Handoff accepted | ESCALATED | 1 | 0 | 1 | No | 1/0/0 |
| Handoff rejected | FAILED | 1 | 0 | 1 | No | 1/0/0 |
| Independent completion | SUCCESS | 2 | 0 | 0 | Yes | 2/1/1 |

Successful clarification selects account_created_date. In the contradictory case the validated selection is subscription_start_date, the draft recommends account_created_date, and the scripted claim checker fails. Acceptance does not run; the iteration budget is exhausted. An accepted handoff ends autonomous execution without completing the task. The earlier full run explicitly recorded ESCALATED and its reason; the final rerun excerpt omitted those two fields.

See [results.json](results.json) for the structured record. These values
are transcribed from recorded local runs, not raw machine-generated output.
The experiment was introduced in commit `a86ad63`; final regression
and experiment reruns were reported on December 15, 2026.

## Limitations

Human responses are synchronous and scripted. No durable waiting or actual specialist assignment is exercised. The scripted checker does not establish live-model judgment accuracy. These results demonstrate application control behavior, not
live-model reliability or human judgment quality.
