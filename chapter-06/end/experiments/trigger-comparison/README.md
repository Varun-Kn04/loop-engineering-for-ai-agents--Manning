# Triggered execution comparison

Chapter 6, Section 6.4.

## Objective

Compare routine execution across manual, scheduled, and event-triggered initiation and examine unattended cases requiring human assistance.

## Run the experiment

From the Chapter 6 `end/` directory, after installing the package:

```bash
python -m examples.trigger_comparison
```

No API key is required.

## Controlled conditions

Use the same DB-001 routine investigation for all three initiation mechanisms. Additional runs use DB-002 with unavailable clarification and DB-004 with accepted handoff. Trusted application profiles select the task and budget; model and human responses are scripted.

## Recorded results

| Scenario | Ticket | Iterations | Clarification requests | Handoff requests | Completion verified | Maker/claim/acceptance calls | Terminal state |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Manual routine | DB-001 | 3 | 0 | 0 | Yes | 3/1/1 | SUCCESS |
| Scheduled routine | DB-001 | 3 | 0 | 0 | Yes | 3/1/1 | SUCCESS |
| Event routine | DB-001 | 3 | 0 | 0 | Yes | 3/1/1 | SUCCESS |
| Event, clarification unavailable | DB-002 | 2 | 1 | 0 | No | 2/0/0 | FAILED |
| Scheduled, handoff accepted | DB-004 | 1 | 0 | 1 | No | 1/0/0 | ESCALATED |

The final rerun confirms three iterations for every routine trigger; the earlier pasted event-routine output omitted its iteration line. All routine runs establish completion. Unavailable clarification stops unresolved; accepted handoff transfers responsibility without completion.

See [results.json](results.json) for the structured record. These values
are transcribed from recorded local runs, not raw machine-generated output.
The experiment was introduced in commit `ba5ad8e`; final regression
and experiment reruns were reported on December 15, 2026.

## Limitations

The trigger inputs are simulated. No scheduler, event transport, durable queue, deduplication, concurrency coordination, or real human interaction is exercised. These results demonstrate application control behavior, not
live-model reliability or human judgment quality.
