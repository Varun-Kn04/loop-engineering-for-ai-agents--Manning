# Independent verification versus reflection

Chapter 4, Section 4.2.3

## What this experiment shows

The DataBridge support agent proposes an incorrect root-cause category for
ticket DB-001. The Chapter 3 reflection step misses the error. Can an
independent verifier detect the error and help the agent correct it?

The experiment compares two approaches using the same scripted model and
simulated product data:

- **Baseline:** Reflection without independent verification.
- **With verification:** Reflection followed by an independent category
  check and one targeted correction.

## Run the experiment

Open a terminal in the Chapter 4 `end/` directory. Use Python 3.11 or later.

If you have not installed the chapter's dependencies, run:

```bash
python -m pip install -e ".[dev]"
```

Then run:

```bash
python examples/chapter04_comparison.py
```

The script prints the comparison as JSON. No API key or live model is
required.

## Expected results

The [recorded results](results.json) show the following:

| Measurement | Baseline | With verification |
| --- | --- | --- |
| Final root-cause category | MAPPING_CONFIGURATION | SOURCE_DATA |
| Offline reference checks passed | 0/8 | 8/8 |
| Model calls | 4 | 5 |
| Harness steps | 3 | 6 |
| Revision performed | No | Yes |
| Independent category check | Not run | FAIL, then PASS |

## What to observe

Reflection allows the incorrect diagnosis to pass. The independent verifier
compares the proposed category with the trusted synchronization-run data
and detects the mismatch.

The agent then receives the verification finding, retrieves additional
evidence through the harness, revises the draft, and passes the category
check. This requires one additional model call and three additional
harness steps in this example.

## Limitations

- The model decisions are scripted. This experiment demonstrates a change
  in control flow, not live-model accuracy or correction ability.
- The runtime verifier checks only the root-cause category. It does not
  check citation existence, claim support, or overall task completion.
- The eight offline reference checks evaluate this specific scenario.
  They do not influence the agent's execution.
- No live-model token usage, cost, or latency is measured.

## Code to explore

Paths are relative to the Chapter 4 `end/` directory.

- `examples/chapter04_comparison.py`: runs the two approaches.
- `src/loop_engineering/verification.py`: implements the category check.
- `src/loop_engineering/verified_loop.py`: integrates verification and
  targeted correction into the reflection loop.
