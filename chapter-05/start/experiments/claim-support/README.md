# Scoped claim-support verification

Chapter 4, Section 4.4.3

## What this experiment shows

A citation can exist without supporting the claim associated with it.
Can a narrowly scoped language model judge distinguish supported claims,
direct contradictions, and claims for which the cited evidence is insufficient?

The experiment uses nine fictional cases, with three author-defined
reference judgments in each category:

- PASS: The cited documentation supports the claim.
- FAIL: The claim contradicts the cited documentation.
- INCONCLUSIVE: The cited documentation provides insufficient evidence.

The live judge receives the customer reply and cited passages, not the
reference judgments.

## Run the experiment

Open a terminal in the Chapter 4 `end/` directory. Use Python 3.11 or later.

### Scripted comparison

If you have not installed the chapter's dependencies, run:

```bash
python -m pip install -e ".[dev]"
```

Then run:

```bash
python -m examples.claim_support_comparison
```

No API key is required. The script prints JSON results using predetermined
model judgments to test the verification and evaluation workflow.

### Optional live-model evaluation

Install the optional OpenAI adapter dependency:

```bash
python -m pip install -e ".[openai]"
```

Configure `OPENAI_API_KEY` privately in your terminal, then run:

```bash
python -m examples.claim_support_live --model gpt-5-mini
```

The script writes `claim-support-live-results.json` locally. Live API calls
may incur charges, and results may vary. Do not commit API credentials.
You can inspect the recorded results without running this experiment.

## Expected results

The scripted comparison reports nine successful citation-existence checks
and nine judgments matching the reference labels. This agreement is expected
because the scripted decisions reuse those labels.

The [recorded live-model results](live-gpt-5-mini-results.json) show one
observed run using GPT-5 mini:

| Reference category | Live judgment | Matches |
| --- | --- | --- |
| Supported | PASS | 3/3 |
| Contradicted | FAIL | 3/3 |
| Insufficient evidence | INCONCLUSIVE | 3/3 |

| Measurement | Recorded result |
| --- | --- |
| Correct judgments | 9/9 |
| False passes | 0 |
| False failures | 0 |
| Input tokens | 1,931 |
| Output tokens | 1,715 |
| Total tokens | 3,646 |
| Summed verification latency | 28,062 ms |
| Mean verification latency | 3,118 ms |

Latency measures the complete verification call for each case, including
evidence preparation and judgment validation. Actual billed cost was not
recorded.

## What to observe

All nine citations exist, including those that do not support the
associated claims. The deterministic baseline therefore passes every case.

The live judge distinguishes the three reference categories in the recorded
run. Unlike the scripted comparison, this evaluates actual model judgments.

When running the live experiment, inspect the individual judgments and
findings rather than only the aggregate count. A valid INCONCLUSIVE judgment
indicates insufficient evidence. An execution error is not a valid judgment;
the current runner records such errors separately and reports an incomplete run.

## Limitations

- Nine short, author-designed cases do not establish general model accuracy
  or repeatability.
- The scripted comparison tests the workflow, not model capability.
- Longer replies, conflicting documents, adversarial evidence, and correlated
  maker/checker errors were not evaluated.
- Claim-support verification does not determine whether the ticket is resolved.
- This experiment uses documentation-only verification. Section 4.5 introduces
  feedback-driven correction and extends the checker with trusted runtime evidence.

## Code to explore

Paths are relative to the Chapter 4 `end/` directory.

- `examples/claim_support_cases.py`: defines the nine reference cases.
- `examples/claim_support_comparison.py`: runs the scripted comparison.
- `examples/claim_support_live.py`: runs the optional live evaluation.
- `src/loop_engineering/claim_support_verification.py`: prepares evidence
  and validates model judgments.
- `src/loop_engineering/llm/openai_claim_support.py`: provides the optional
  OpenAI adapter.
