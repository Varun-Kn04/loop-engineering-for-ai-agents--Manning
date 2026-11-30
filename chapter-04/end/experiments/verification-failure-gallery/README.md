# Verification failure gallery

Chapter 4, Section 4.6

## What this experiment shows

Can a draft pass every implemented verification check and still fail to
answer the customer's question?

This experiment uses three deliberately constructed cases for ticket DB-001.
Each demonstrates a different limitation of verification or correction.
The maker's revisions and the judge's decisions are scripted.

## Run the experiment

Open a terminal in the Chapter 4 `end/` directory. Use Python 3.11 or later.

If you have not installed the chapter's dependencies, run:

```bash
python -m pip install -e ".[dev]"
```

Then run:

```bash
python -m examples.verification_failure_gallery
```

The script prints the results as JSON. No API key or live model is required.

## Expected results

The [recorded results](results.json) were transcribed from the console
output of a scripted demonstration.

| Case | Initial checks pass | Final checks pass | Reference acceptable |
| --- | --- | --- | --- |
| Incomplete answer | Yes | Yes | No |
| Loss of useful content | No | Yes | No |
| Incorrect judge | Yes | Yes | No |

All three final drafts pass the implemented checks, but none satisfies
the author-defined reference assessment. These assessments are separate
from runtime verification and do not influence the loop's execution.

## What to observe

### Incomplete answer

The response states that DataBridge processes records independently.
The cited documentation supports this statement, but the response does
not explain why two records are missing from the customer's run.
A supported claim is not necessarily a complete answer.

### Loss of useful content

The initial response explains that eight records succeeded and two were
rejected because their signup dates were invalid. It also makes an
unsupported claim about hourly retries.

The scripted judge returns INCONCLUSIVE. The correction removes the
unsupported retry claim but also discards the ticket-specific explanation.
The revised draft passes verification while providing less useful information.

### Incorrect judge

The response claims that one rejected record prevents all other records
from synchronizing. This contradicts the documentation, but the judge
is deliberately scripted to return PASS. The loop accepts the verification
result without requesting correction.

## Limitations

- These are controlled demonstrations of failure mechanisms, not
  measurements of live-model failure rates.
- The reference assessments are predefined by the author, not generated
  by an independent automated evaluator.
- Passing all implemented checks does not establish that the support
  task is complete.
- The experiment does not evaluate a general stopping policy or
  production ticket-resolution accuracy.

## Code to explore

Paths are relative to the Chapter 4 `end/` directory.

- `examples/verification_failure_gallery.py`: defines and runs the
  three failure cases.
- `src/loop_engineering/verified_loop.py`: implements correction and
  re-verification.
- `src/loop_engineering/draft_verification.py`: combines verification results.
- `tests/test_chapter04_failure_gallery.py`: protects the expected
  behavior through regression tests.
