# Section 5.5: Failure handling

## Objective

Evaluate bounded retries and repairs while preserving the application's
permission boundaries and stopping policies.

Use DB-001, a six-iteration budget, 3,000 synthetic tokens, 60 simulated
seconds, USD 0.01 estimated cost, and a futility threshold of two.
Inject model failures into scripted decisions rather than contacting a
live provider. Failed requests consume known synthetic resources.

The baseline uses generic model errors. Both arms of the paired comparison
use the same typed transient faults, so enabling the recovery policy is
the only change within each pair. The policy permits two retries per
logical request and two repair iterations per investigation.

## Reproduce

From the Chapter 5 `end/` directory:

```bash
python -m examples.failure_baseline
python -m examples.failure_comparison
python -m pytest -q tests/test_chapter05_failure.py tests/test_chapter05_loop.py
```

## Recorded baseline

See [baseline-results.json](baseline-results.json).

| Scenario | Outcome | Iterations | Calls | Harness steps | Synthetic tokens | Simulated seconds |
|---|---|---:|---:|---:|---:|---:|
| Temporary model failure | FAILED | 1 | 1 | 0 | 100 | 2 |
| Invalid tool arguments | FAILED | 1 | 1 | 1 | 100 | 2 |
| Prohibited operation | FAILED | 1 | 1 | 1 | 100 | 2 |
| Incorrect draft | SUCCESS | 2 | 5 | 2 | 390 | 9 |
| Persistent model failure | FAILED | 1 | 1 | 0 | 100 | 2 |

The incorrect draft succeeds through the existing verification-feedback
path. Bounded recovery adds explicit classification and allowances, not
an entirely new correction mechanism.

## Recorded paired comparison

See [comparison-results.json](comparison-results.json). The first five
baseline records match the original results apart from added fault,
checker-input, and recovery metadata. Two additional scenarios test
repair exhaustion and checker unavailability.

| Scenario | Outcome before / after | Iterations before / after | Calls before / after | Tokens before / after | Retries / repairs started |
|---|---|---|---|---|---|
| Temporary model failure | FAILED / SUCCESS | 1 / 1 | 1 / 4 | 100 / 340 | 1 / 0 |
| Invalid tool arguments | FAILED / SUCCESS | 1 / 3 | 1 / 5 | 100 / 440 | 0 / 1 |
| Prohibited operation | FAILED / FAILED | 1 / 1 | 1 / 1 | 100 / 100 | 0 / 0 |
| Incorrect draft | SUCCESS / SUCCESS | 2 / 2 | 5 / 5 | 390 / 390 | 0 / 1 |
| Persistent model failure | FAILED / FAILED | 1 / 1 | 1 / 3 | 100 / 300 | 2 / 0 |
| Persistent invalid proposal | FAILED / FAILED | 1 / 3 | 1 / 3 | 100 / 300 | 0 / 2 |
| Checker unavailable | FUTILITY / FAILED | 2 / 1 | 4 / 4 | 300 / 250 | 2 / 0 |

Both artifacts were recorded during local executions. Exact local commit
SHAs and separate post-experiment regression runs were not recorded.

## Interpretation and limitations

Recovery restores two successful outcomes while retaining the existing
incorrect-draft success. The prohibited action remains blocked.
Persistent failures exhaust their allowances without completing.

In the unavailable-checker scenario, recovery uses one maker call and
three claim-checker attempts. The controller retains an INCONCLUSIVE
judgment, skips acceptance, and aborts without repair. A fourth scripted
checker attempt could succeed but is outside the configured allowance.

Across the seven selected scenarios, successes increase from one to three.
Attempted model calls increase from 14 to 25, and synthetic token consumption
increases from 1,190 to 2,120. No baseline success is lost.

These are controlled fault-injection results, not estimates of production
failure rates, recovery effectiveness, or provider costs.
