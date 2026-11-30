# Chapter 4 start: the Chapter 3 architectures

This is the completed Chapter 3 implementation and the starting point for Chapter 4. It contains reason-act, plan-then-execute, reflection, and architecture mismatch examples. Independent runtime verification is introduced in the sibling `end/` directory.

## Setup

Use Python 3.11 or later. Open a terminal in the folder containing this README and `pyproject.toml`. Create and activate a virtual environment, then run:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

No API key is required. To revisit the Chapter 3 examples, run `python examples/reflection.py` or `python examples/reason_act.py` from this directory. See [Chapter 3 end](../../chapter-03/end/README.md) for the full example guide. Continue with [Chapter 4 end](../end/README.md) as the chapter introduces verification and correction.
