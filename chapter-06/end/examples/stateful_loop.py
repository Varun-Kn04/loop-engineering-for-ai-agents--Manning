"""Run the scripted DB-001 investigation with explicit loop state.

Keep the naive loop's decisions and stopping behavior unchanged while
retaining observations and execution state for inspection.

Chapter 2.
"""
from demo_support import make_demo, print_results
from loop_engineering.loop_state import LoopState
from loop_engineering.stateful_loop import run_stateful_loop


def main() -> None:
    harness, model, ticket = make_demo()
    # Unlike the naive loop, this state remains inspectable after return.
    state = LoopState(ticket)
    # Same four decisions and draft; only state ownership changes.
    run_stateful_loop(harness, state)
    print_results(harness.results)
    print(f"Goal: {state.goal}")
    # Four decisions return, but only the first three add tool observations.
    print(f"Iterations: {state.iteration}")
    print(f"Observations retained: {len(state.observations)}")
    print(f"Last result: {state.last_result.kind}")
    print(f"Prior observations per request: {[len(x.prior_observations) for x in harness.inputs]}")


if __name__ == "__main__":
    main()
