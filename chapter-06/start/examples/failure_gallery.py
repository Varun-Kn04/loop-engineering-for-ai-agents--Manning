"""Demonstrate runaway execution and premature completion with DB-001.

An external guard stops repeated inspections. A separate scenario returns
an incorrect draft that the loop accepts without verification.

Chapter 2.
"""
from demo_support import DemoStopped, make_demo, print_results
from loop_engineering.loop_state import LoopState
from loop_engineering.stateful_loop import run_stateful_loop


def main() -> None:
    # Run both failure scenarios using the same support ticket.
    for scenario in ("repeat", "premature"):
        harness, model, ticket = make_demo(scenario)
        state = LoopState(ticket)
        print(f"Scenario: {scenario}")
        try:
            draft = run_stateful_loop(harness, state)
        except DemoStopped as exc:
            # The external guard stops repeated inspections after six steps.
            # The loop itself does not know that it is stuck.
            print_results(harness.results)
            print(str(exc))
        else:
            # The loop stops as soon as a draft is returned,
            # without checking whether the explanation is correct.
            print_results(harness.results)
            print(f"Draft category: {draft.category}")
            print(f"Draft reply: {draft.customer_reply}")
            print(f"Citation: {draft.citations[0]}")
            # Show how the caller incorrectly treats a draft as completion.
            # No reply is sent and no ticket is closed.
            print("Naive caller verdict: complete (because a draft returned)")
        print(f"Iterations: {state.iteration}; observations: {len(state.observations)}")
        print()


if __name__ == "__main__":
    main()
