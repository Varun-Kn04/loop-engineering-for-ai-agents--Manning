# Chapter 3 start: the Chapter 2 loop

This is the completed Chapter 2 implementation and the starting point for Chapter 3. It contains the single-step harness, naive loop, stateful loop, and instrumentation. Chapter 3 introduces alternative loop architectures in the sibling `end/` directory.

## Setup

Use Python 3.11 or later. Open a terminal in the folder containing this README and `pyproject.toml`. Create and activate a virtual environment, then run:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

No API key is required. To revisit the Chapter 2 baseline, run `python examples/stateful_loop.py` or `python examples/compare_loops.py` from this directory. See [Chapter 2 end](../../chapter-02/end/README.md) for the full example guide. Continue with [Chapter 3 end](../end/README.md) as the chapter introduces new architectures.
