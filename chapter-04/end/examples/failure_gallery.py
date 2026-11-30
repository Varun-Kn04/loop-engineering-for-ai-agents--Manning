"""Demonstrate two ways our stateful loop can fail.

This example runs the same DB-001 ticket with two different sets of
prepared model decisions.

In the runaway scenario, the agent keeps inspecting the same run
without gathering new evidence. An external guard stops the example
after six steps because the loop cannot recognize that it is stuck.

In the premature-victory scenario, the agent returns an incorrect
mapping diagnosis without inspecting the rejected records. The loop
accepts the draft as a reason to stop without checking the evidence.

These examples show why repeating steps and recording state are not
enough to determine whether the investigation is progressing or
whether the final answer is acceptable.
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
