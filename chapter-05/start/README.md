# Chapter 5: Starting implementation

This directory contains the Chapter 4 verification and self-correction
baseline for Chapter 5 of *Loop Engineering for AI Agents*. The sibling
`end/` directory contains the implementation after stopping criteria,
budgets, futility detection, and bounded recovery are introduced.

## Baseline capabilities

- Independent root-cause verification against trusted product data.
- Deterministic citation-existence checks.
- A scoped model-based claim-support checker.
- Coordinated verification and feedback-driven correction.
- One bounded correction attempt, with at most one additional read-only
  evidence request, followed by re-verification.

## Getting started

Use Python 3.11 or later. Open a terminal in this Chapter 5 `start/` directory.

Install the chapter's dependencies:

```bash
python -m pip install -e ".[dev]"
```

Run the regression tests:

```bash
python -m pytest -q
```

All automated tests and scripted experiments work without a live model or
API key. Earlier chapter examples remain in `examples/` for continuity.

## Run the scripted experiments

Follow the experiments in chapter order. Run each command from this
`start/` directory.

| Section | Command | Experiment guide |
| --- | --- | --- |
| 4.2 Independent verification | `python examples/chapter04_comparison.py` | [DB-001 verification](experiments/db001-verification/README.md) |
| 4.3 Citation existence | `python examples/citation_comparison.py` | [Citation existence](experiments/citation-existence/README.md) |
| 4.4 Claim support | `python -m examples.claim_support_comparison` | [Claim support](experiments/claim-support/README.md) |
| 4.5 Feedback correction | `python -m examples.feedback_correction_comparison` | [Feedback correction](experiments/feedback-correction/README.md) |
| 4.6 Verification failures | `python -m examples.verification_failure_gallery` | [Verification failure gallery](experiments/verification-failure-gallery/README.md) |

Each guide explains what the experiment demonstrates, how to run it,
what results to expect, and its limitations. The scripts print JSON
results. Scripted model decisions demonstrate the workflow, not live-model
accuracy or correction ability.

## Optional live-model experiments

The recorded results are included in the experiment directories. You can
inspect them without making API calls.

To run the live experiments, install the optional OpenAI adapter dependency:

```bash
python -m pip install -e ".[openai]"
```

Configure `OPENAI_API_KEY` privately in your terminal.

| Section | Command | Experiment guide |
| --- | --- | --- |
| 4.4 Live claim-support evaluation | `python -m examples.claim_support_live --model gpt-5-mini` | [Claim support](experiments/claim-support/README.md) |
| 4.5 Live feedback correction | `python -m examples.feedback_correction_live --version evidence-aware` | [Feedback correction](experiments/feedback-correction/README.md) |

The feedback-correction runner also supports `--version original` and
`--version improved` to explore the earlier configurations.

These commands write local JSON result files. Live API calls may incur
charges, and outcomes may differ from the recorded results. Never commit
API credentials or include them in experiment files.

### Model provider independence

OpenAI is used as an example provider for the optional live experiments.
The agent, harness, verification checks, and correction loop depend on
the `LanguageModel` interface rather than a provider SDK. Other capable
LLM APIs can be used through compatible adapters that return the expected
decision types. The live experiment runners also require model-name and
token-usage information from their adapters.

## Code structure

The earlier chapter files remain available. The main files introduced
or extended in Chapter 4 are:

```text
start/
├── examples/
│   ├── chapter04_comparison.py          # Compares reflection and verification
│   ├── citation_comparison.py           # Checks citation existence
│   ├── claim_support_cases.py           # Defines nine reference cases
│   ├── claim_support_comparison.py      # Tests the scripted judge workflow
│   ├── claim_support_live.py            # Evaluates a live judge
│   ├── feedback_correction_comparison.py # Tests bounded correction
│   ├── feedback_correction_live.py      # Compares live correction configurations
│   └── verification_failure_gallery.py # Demonstrates verification limitations
├── src/loop_engineering/
│   ├── verification.py                  # Checks the root-cause category
│   ├── citation_verification.py         # Resolves documentation citations
│   ├── claim_support_verification.py    # Checks factual claims against evidence
│   ├── draft_verification.py            # Coordinates verification checks
│   ├── verified_loop.py                 # Adds correction and re-verification
│   ├── types.py                         # Extends model decision types
│   └── llm/
│       ├── base.py                      # Defines the model interface
│       ├── openai_claim_support.py       # Optional live judge adapter
│       └── openai_repair.py              # Optional live maker adapter
├── experiments/
│   ├── db001-verification/              # Category verification results
│   ├── citation-existence/              # Citation lookup results
│   ├── claim-support/                   # Claim-support evaluation results
│   ├── feedback-correction/             # Correction experiment results
│   └── verification-failure-gallery/    # Controlled failure demonstrations
├── data/                                # Fictional tickets and product evidence
├── tests/                               # Automated regression tests
├── pyproject.toml                       # Dependencies and test configuration
├── .gitignore                           # Excludes locally generated files
└── README.md                            # Chapter setup and experiment guide
```

Each experiment directory contains a guide and recorded results.
The tree highlights the Chapter 4 changes rather than listing every
file inherited from previous chapters.

## Suggested reading order

Read the relevant manuscript section, run its scripted example, and
inspect the corresponding implementation under `src/loop_engineering/`.
Use the experiment guides to compare your output with the recorded results.

The live-model experiments are optional. The tests protect the behaviors
demonstrated in the chapter; you do not need to read every test to follow
the examples.

Compare the Chapter 5 `start/` and `end/` directories to see how the
existing agent evolves.

## Important limits

These are controlled teaching examples, not a production support system.

Passing every implemented check does not establish that the support task
is complete. An INCONCLUSIVE result preserves uncertainty rather than
inventing a verdict. Offline reference assessments do not control runtime
verification.

The examples do not send customer replies or close tickets. This baseline allows one bounded correction attempt. General stopping
policies are not yet implemented in this snapshot.
