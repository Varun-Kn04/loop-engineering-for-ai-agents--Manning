"""Compare the three loop versions using the same DB-001 scenarios.

This example runs the supported investigation, repeated inspection,
and premature-victory scenarios through the naive, stateful, and
instrumented loops.

Each run uses a fresh model and harness with the same prepared
decisions and product data. This lets us check whether adding
state and instrumentation changes the execution behavior.

The comparison reports how many model decisions were requested
and why execution ended. It does not check answer correctness.
"""
from demo_support import DemoStopped, make_demo
from loop_engineering.instrumented_loop import run_instrumented_loop
from loop_engineering.loop_state import LoopState
from loop_engineering.naive_loop import run_until_draft
from loop_engineering.stateful_loop import run_stateful_loop

# Each scenario is repeated with every loop version, not a new ticket.
SCENARIOS = (
    ("investigation", "Supported investigation"),
    ("repeat", "Repeated inspection"),
    ("premature", "Unsupported mapping diagnosis"),
)
VERSIONS = ("naive", "stateful", "instrumented")


def compare_one(scenario: str, version: str) -> tuple[int, str]:
    """Run one scenario through one loop version.

    Create a fresh environment, run the selected loop, and return
    the number of model requests and the reason execution ended.
    """
    # Fresh fixtures and model for every version keep the comparison fair.
    harness, model, ticket = make_demo(scenario)
    state = LoopState(ticket)
    try:
        if version == "naive":
            run_until_draft(harness, ticket)
        elif version == "stateful":
            run_stateful_loop(harness, state)
        elif version == "instrumented":
            # Discard trace events here: compare decisions, not log formatting.
            run_instrumented_loop(harness, state, lambda event: None)
        else:
            raise ValueError(f"Unknown loop version: {version}")
    except DemoStopped:
        # This limit belongs to the demo harness, not the loop controller.
        reason = "external_guard"
    else:
        reason = "draft_returned"
    return len(model.requests), reason


def main() -> None:
    """Run all nine comparisons and print the results as a table."""
    print("Scenario | Naive | Stateful | Instrumented | Exit reason")
    print("--- | ---: | ---: | ---: | ---")
    for scenario, label in SCENARIOS:
        results = {version: compare_one(scenario, version) for version in VERSIONS}
        counts = [results[version][0] for version in VERSIONS]
        reasons = {results[version][1] for version in VERSIONS}
        # A difference in exit reason would mean behavior changed.
        if len(reasons) != 1:
            raise AssertionError(f"Different exit reasons for {scenario}: {reasons}")
        print(f"{label} | {counts[0]} | {counts[1]} | {counts[2]} | {reasons.pop()}")


if __name__ == "__main__":
    main()
