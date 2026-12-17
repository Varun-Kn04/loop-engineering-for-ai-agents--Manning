# Section 5.4: Futility detection

## Objective

Compare budget-only execution with progress-aware stopping. Use the same
DB-001 task, scripted decisions, synthetic resource measurements, and budget
of six iterations, 3,000 tokens, 60 simulated seconds, and USD 0.01.

The baseline runs four scenarios. The paired comparison also includes
oscillating drafts and delayed success, and applies a threshold of two
consecutive iterations without observed progress. Delayed success is also
evaluated with a threshold of three.

Distinct observations counted after execution are diagnostic information,
not a general measure of useful progress.

## Reproduce

From the Chapter 5 `end/` directory:

```bash
python -m examples.futility_baseline
python -m examples.futility_comparison
python -m pytest -q tests/test_chapter05_progress.py tests/test_chapter05_loop.py
```

## Recorded baseline

See [baseline-results.json](baseline-results.json).

| Scenario | Iterations | Calls | Synthetic tokens | Simulated seconds | Estimated USD | Outcome |
|---|---:|---:|---:|---:|---:|---|
| Repeated inspection | 6 | 6 | 600 | 12 | 0.00084 | BUDGET_EXHAUSTED |
| Repeated incomplete draft | 6 | 14 | 1,160 | 28 | 0.00164 | BUDGET_EXHAUSTED |
| Productive investigation | 4 | 8 | 680 | 16 | 0.00096 | SUCCESS |
| Temporary stagnation | 5 | 9 | 780 | 18 | 0.00110 | SUCCESS |

Repeated inspection returns six observations but only one distinct
observation. Repeated drafting retains the same unsatisfied requirements.
Temporary stagnation succeeds after one redundant inspection.

## Recorded paired comparison

See [comparison-results.json](comparison-results.json). The first four
budget-only records match the recorded baseline. Each pair uses identical
scripted maker proposals.

| Scenario | Iterations before / after | Calls before / after | Tokens before / after | Outcome before / after |
|---|---|---|---|---|
| Repeated inspection | 6 / 3 | 6 / 3 | 600 / 300 | BUDGET_EXHAUSTED / FUTILITY |
| Repeated incomplete draft | 6 / 5 | 14 / 11 | 1,160 / 920 | BUDGET_EXHAUSTED / FUTILITY |
| Productive investigation | 4 / 4 | 8 / 8 | 680 / 680 | SUCCESS / SUCCESS |
| Temporary stagnation | 5 / 5 | 9 / 9 | 780 / 780 | SUCCESS / SUCCESS |
| Oscillating drafts | 6 / 4 | 18 / 12 | 1,440 / 960 | BUDGET_EXHAUSTED / FUTILITY |
| Delayed success | 6 / 3 | 10 / 3 | 880 / 300 | SUCCESS / FUTILITY |

Both recorded artifacts come from local executions. Exact local commit
SHAs and separate post-experiment regression runs were not recorded.

## Interpretation and limitations

The three deliberately unproductive scenarios avoid 12 model calls and
1,020 synthetic tokens out of 3,200 (31.875%). Productive investigation
and temporary stagnation retain successful outcomes with unchanged usage.

The oscillation history is IMPROVED, IMPROVED, REGRESSED, UNCHANGED,
with consecutive no-progress counts of 0, 0, 1, 2. Returning to the
previous R1/R2 reference does not reset the counter.

Delayed success stops prematurely at threshold two. Threshold three
restores SUCCESS in six iterations, ten calls, and 880 synthetic tokens.
The 580 tokens avoided by premature termination do not represent a
successful optimization.

These controlled scenarios demonstrate controller behavior, not live-model
quality, production savings, or an optimal threshold. No live API calls
are made.
