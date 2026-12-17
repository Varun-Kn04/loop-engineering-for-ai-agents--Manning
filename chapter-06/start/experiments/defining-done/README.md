# Section 5.1: Defining done

## Objective

Demonstrate that a draft can pass coordinated verification without satisfying
the customer's request.

Three fixed DB-001 drafts share the same trusted run evidence and product
documentation. The category and citation checks execute normally, while
claim-support judgments are scripted to pass. Independent reference assessments
label the completeness of each draft and are not supplied to the verifier.
The task specification declares requirements but does not enforce them in
this experiment.

## Reproduce

From the Chapter 5 `end/` directory:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q tests/test_chapter05_task_spec.py
python -m examples.defining_done
```

## Recorded results

| Draft | Existing verification passes | Reference acceptable | Scripted judge calls |
|---|---|---|---:|
| Generic statement | Yes | No | 1 |
| Incomplete explanation | Yes | No | 1 |
| Complete explanation | Yes | Yes | 1 |

The [recorded JSON](isolated-results.json) comes from an isolated execution
using a reconstructed subset of the inherited modules and fixtures.
That execution reported 12 passing focused tests (Python 3.13.5,
pytest 9.0.2, 0.05 seconds). It was not a full checkout of the repository.

A separate local repository run on December 1, 2026 reported 166 passing
tests. A terminal screenshot corroborates the complete-explanation case,
but the full experiment output and exact local commit SHA were not recorded.
The isolated JSON is retained as its own execution artifact.

## Interpretation and limitations

All three drafts contain supported facts, but only the complete explanation
answers the customer's question. Explicit completion requirements make the
coverage gap visible; Section 5.2 evaluates those requirements.

These constructed cases demonstrate verifier coverage, not live-model accuracy.
No live API calls, product changes, or ticket-closing actions are involved.
