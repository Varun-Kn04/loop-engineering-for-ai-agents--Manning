# Citation existence versus claim support

Chapter 4, Section 4.3.3

## What this experiment shows

Can a verifier establish that a documentation citation exists without
determining whether it supports the customer reply?

This experiment uses three constructed drafts with different citation
conditions: a relevant section, a missing section, and an existing but
irrelevant section.

## Run the experiment

Open a terminal in the Chapter 4 `end/` directory. Use Python 3.11 or later.

If you have not installed the chapter's dependencies, run:

```bash
python -m pip install -e ".[dev]"
```

Then run:

```bash
python examples/citation_comparison.py
```

The script prints the results as JSON. No API key or language model is
required.

## Expected results

The [recorded results](results.json) show the following:

| Case | Citation lookup | Existence verification | Reference support |
| --- | --- | --- | --- |
| Existing relevant citation | FOUND | PASS | SUPPORTED_BY_SECTION |
| Missing section | MISSING | FAIL | NO_SECTION |
| Existing irrelevant citation | FOUND | PASS | NOT_SUPPORTED_BY_SECTION |

The reference support labels are defined separately by the author.
They are not produced by the runtime verifier.

## What to observe

The first and third citations both resolve successfully. However, the
third cites documentation about partial synchronization outcomes to
support an incorrect field-mapping diagnosis. The cited section exists
but does not establish that claim.

The verifier checks citation existence, not the meaning of the cited
passage. This limitation motivates the claim-support checker in
Section 4.4.

## Limitations

- A PASS establishes citation existence only.
- The support-resolution rules require at least one citation, and every
  supplied citation must resolve. An empty citation list returns FAIL.
- Unavailable documentation can result in INCONCLUSIVE rather than FAIL.
- The experiment does not measure claim-support accuracy or overall
  ticket resolution.

## Code to explore

Paths are relative to the Chapter 4 `end/` directory.

- `examples/citation_comparison.py`: defines and runs the three cases.
- `src/loop_engineering/citation_verification.py`: resolves citations
  and produces deterministic verification results.
