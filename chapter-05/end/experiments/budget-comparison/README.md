# Section 5.3: Controlled budget comparison

## Objective

Measure how resource limits affect stopping outcomes while keeping the
task and model decisions fixed.

The scripted DB-001 investigation inspects the run and rejected records,
proposes an incomplete response, then proposes a complete response.
Deterministic verification runs normally; model judgments are scripted.

Each model role reports fixed synthetic consumption:

| Role | Input tokens | Output tokens | Simulated seconds |
|---|---:|---:|---:|
| Maker | 60 | 40 | 2 |
| Claim support | 30 | 20 | 1 |
| Acceptance | 50 | 40 | 3 |

Illustrative prices are USD 1 per million input tokens and USD 2 per
million output tokens. The simulated clock advances during model calls
only, excluding tool execution and Python overhead.

## Reproduce

From the Chapter 5 `end/` directory:

```bash
python -m examples.budget_comparison
python -m pytest -q tests/test_chapter05_budget.py tests/test_chapter05_loop.py
```

## Recorded results

The [recorded JSON](results.json) contains the six scripted executions.
The exact local commit SHA and separate post-experiment regression run
were not recorded.

| Case | Iterations | Calls | Tokens | Simulated seconds | Estimated USD | Terminal state | Denial | Overrun |
|---|---:|---:|---:|---:|---:|---|---|---|
| Sufficient budget | 4 | 8 | 680 | 16 | 0.00096 | SUCCESS | None | None |
| Iteration limit | 3 | 5 | 440 | 10 | 0.00062 | BUDGET_EXHAUSTED | ITERATIONS | None |
| Token limit | 3 | 5 | 440 | 10 | 0.00062 | BUDGET_EXHAUSTED | TOKENS | None |
| Time limit | 4 | 7 | 590 | 13 | 0.00083 | BUDGET_EXHAUSTED | TIME | None |
| Cost limit | 3 | 5 | 440 | 10 | 0.00062 | BUDGET_EXHAUSTED | COST | COST |
| Successful overrun | 4 | 8 | 680 | 16 | 0.00096 | SUCCESS | None | TOKENS |

## Interpretation and limitations

Iteration and token exhaustion retain the incomplete draft and its failing
acceptance judgments. The time-limited run retains passing verification
but cannot execute acceptance. The cost-limited run exceeds its estimated
limit by USD 0.00002 before further work is denied.

The successful-overrun case admits the final acceptance call at 590 tokens
and records success at 680, exceeding its 600-token limit by 80 tokens.
Completion and budget compliance are distinct under operation-boundary
enforcement.

The controller executes normally, but resource measurements are synthetic
and model decisions are scripted. These results do not establish actual
provider prices, billing, latency, or model correction ability.
