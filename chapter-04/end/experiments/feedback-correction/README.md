# Feedback-driven correction

Chapter 4, Section 4.5.4

## What this experiment shows

Verification can identify problems in a draft. Can the agent use those
findings to correct the draft, and can the verifier detect new problems
introduced during correction?

Each case allows one correction attempt and at most one additional
read-only tool action requested by the maker. All applicable checks are
rerun after revision.

## Run the experiment

Open a terminal in the Chapter 4 `end/` directory. Use Python 3.11 or later.

### Scripted comparison

If you have not installed the chapter's dependencies, run:

```bash
python -m pip install -e ".[dev]"
```

Then run:

```bash
python -m examples.feedback_correction_comparison
```

No API key is required. The script prints the results as JSON using
predetermined revisions and judgments.

### Optional live-model experiments

Install the optional OpenAI adapter dependency:

```bash
python -m pip install -e ".[openai]"
```

Configure `OPENAI_API_KEY` privately in your terminal, then run:

```bash
python -m examples.feedback_correction_live --version evidence-aware
```

To explore the earlier configurations, run:

```bash
python -m examples.feedback_correction_live --version original
python -m examples.feedback_correction_live --version improved
```

The evidence-aware configuration is the default. Each command writes
a local JSON results file named after its configuration. Live API calls
may incur charges, and outcomes may vary. Do not commit API credentials.
You can inspect the recorded results without making live API calls.

## Expected results

### Scripted comparison

The [recorded scripted results](scripted-correction-results.json) show
that one of five initial drafts passes all implemented verification checks.
After correction, four of five drafts pass. The remaining draft introduces
a new citation error, which is detected during re-verification.

### Recorded live-model results

Both maker and judge used GPT-5 mini in the recorded runs. The five
constructed drafts concern the same DB-001 ticket, not five independent
tickets.

| Configuration | Before correction | After correction | Maker calls | Judge calls |
| --- | --- | --- | --- | --- |
| [Original](live-correction-failed-results.json) | 1/5 | 1/5 | 4 | 3 |
| [Improved](live-correction-improved-results.json) | 1/5 | 1/5 | 4 | 7 |
| [Evidence-aware](live-correction-evidence-aware-results.json) | 1/5 | 5/5 | 4 | 7 |

| Configuration | Input tokens | Output tokens | Total tokens | Summed request latency (s) |
| --- | --- | --- | --- | --- |
| Original | 3,040 | 4,110 | 7,150 | 87.228 |
| Improved | 4,805 | 6,609 | 11,414 | 111.081 |
| Evidence-aware | 6,354 | 8,045 | 14,399 | 127.904 |

Latency is the sum of individual model request durations, not the
end-to-end execution time.

## What to observe

The three configurations illustrate different problems encountered while
developing feedback-driven correction.

- **Original:** All four revised drafts violated the citation contract.
- **Improved:** Additional citation and action constraints helped all
  four revisions pass deterministic checks. However, the documentation-only
  judge lacked runtime evidence needed to assess ticket-specific claims.
- **Evidence-aware:** The judge received independently retrieved,
  customer-scoped runtime evidence and corresponding verification
  instructions. All four revised drafts passed the implemented checks.

The original result file is named `failed` because of its observed
outcome. It does not imply that every rerun must fail.

Manual review of the evidence-aware drafts found the core diagnosis,
record counts, rejected records, and product behavior consistent with
the supplied evidence. However, the judge sometimes inferred future
resynchronization success more strongly than the evidence supports.
The initial supported draft was also not a complete answer to the ticket.

## Limitations

- Scripted decisions demonstrate control flow, not model accuracy or
  self-correction ability.
- The live results describe one recorded run per configuration using
  five constructed drafts for one ticket.
- The evidence-aware configuration changes both the judge's evidence
  and its instructions. The experiment does not isolate their individual effects.
- Verification pass counts are not task-success rates.
- Manual review observations are qualitative, not independent scored
  labels. The recorded `manual_review` fields remain null.
- Model request failures can affect pass counts. Inspect the individual
  call records and correction outcomes before interpreting a new run.
- The correction limit is specific to this demonstration. The experiment
  does not establish a general stopping policy, completeness guarantee,
  or production reliability.

## Code to explore

Paths are relative to the Chapter 4 `end/` directory.

- `examples/feedback_correction_comparison.py`: runs the scripted comparison.
- `examples/feedback_correction_live.py`: runs and records the optional
  live experiments.
- `src/loop_engineering/verified_loop.py`: implements bounded correction
  and re-verification.
- `src/loop_engineering/draft_verification.py`: coordinates verification checks.
- `src/loop_engineering/claim_support_verification.py`: prepares documentation
  and optional trusted runtime evidence for the judge.
