# Section 5.2: Task acceptance comparison

## Objective

Compare the existing verifier's all-pass condition with staged task completion.
Acceptance evaluates each declared requirement only after coordinated
verification passes. Offline reference labels remain outside model requests.

## Scripted comparison

From the Chapter 5 `end/` directory:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q tests/test_chapter05_acceptance.py
python -m examples.acceptance_comparison
```

| Case | Existing checks pass | Task complete |
|---|---|---|
| Generic statement | Yes | No |
| Incomplete explanation | Yes | No |
| Complete explanation | Yes | Yes |

Scripted judgments test application control flow, not model accuracy.
Malformed judgment sets and skipped acceptance stages cannot establish completion.

A local regression run on December 1, 2026 reported 195 passing tests.
A screenshot corroborates the final scripted case, but the complete output,
test duration, and exact local commit SHA were not recorded.

## Optional live comparison

Six fixed drafts reuse the three baseline cases and add a paraphrase,
incorrect counts, and a category/reply inconsistency. Reference labels are
defined in `examples/acceptance_cases.py`. Missing causal explanations receive
FAIL for R4 in the live reference labels; the scripted comparison uses
INCONCLUSIVE. Both prevent completion.

Install the optional provider dependency and configure `OPENAI_API_KEY`
privately before running:

```bash
python -m pip install -e ".[openai]"
python -m examples.acceptance_live --model gpt-5-mini
```

The runner writes `acceptance-live-results.json`. It reuses the same
verification result for the baseline and staged completion comparison.
Execution errors are excluded from accuracy and stop the experiment.
Genuine INCONCLUSIVE judgments remain scored outcomes. Missing token
measurements are unknown, not zero.

## Recorded live results

The [recorded JSON](live-gpt-5-mini-results.json) is from December 1, 2026,
using `gpt-5-mini` for both checkers. The accompanying local regression
run reported 205 passing tests in 9.10 seconds. The exact local commit SHA
and provider model snapshot were not recorded.

| Case | Claim support | R1 | R2 | R3 | R4 | Complete |
|---|---|---|---|---|---|---|
| Generic statement | PASS | FAIL | FAIL | FAIL | FAIL | No |
| Incomplete explanation | PASS | PASS | FAIL | FAIL | FAIL | No |
| Complete explanation | PASS | PASS | PASS | PASS | PASS | Yes |
| Paraphrased complete | PASS | PASS | PASS | PASS | PASS | Yes |
| Incorrect counts | FAIL | NOT_RUN | NOT_RUN | NOT_RUN | NOT_RUN | No |
| Inconsistent explanation | FAIL | NOT_RUN | NOT_RUN | NOT_RUN | NOT_RUN | No |

Category and citation checks passed in all six cases. The baseline matched
4/6 completion references, falsely accepting two incomplete drafts.
Staged acceptance matched 6/6 with no false completions or false rejections.
All 16 scored requirement judgments matched their labels; two drafts
did not reach acceptance. No execution errors were recorded.

| Measurement | Claim support | Acceptance |
|---|---:|---:|
| Model-interface calls | 6 | 4 |
| Input tokens | 2,840 | 2,656 |
| Output tokens | 2,365 | 3,040 |
| Total tokens | 5,205 | 5,696 |
| Summed model-call latency (ms) | 54,223 | 57,362 |

Total measured case latency was 111,669 ms, and total token consumption
was 10,901. Acceptance added approximately 109.4% token consumption
relative to claim support alone.

## Interpretation and limitations

Staged acceptance detects missing explanations and accepts equivalent wording.
It avoids two acceptance calls, but the claim checker rejects the contradictory
explanation before acceptance can independently evaluate R4.

Requirement-level agreement is conditional on reaching acceptance.
One run with six fictional drafts and the same model for both judges does
not establish general reliability. The baseline is not a separately timed
run. Model-interface call counts do not establish underlying API retry
counts, and no monetary cost is estimated. Live results may vary.
