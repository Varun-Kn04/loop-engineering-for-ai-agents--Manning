"""Run the four-step DB-001 investigation using the naive loop.

The example uses prepared model decisions to inspect the sync run,
examine rejected records, search documentation, and return a draft.

It prints the decisions and observations so we can see how the
investigation continues beyond the first step.
"""
from demo_support import make_demo, print_results
from loop_engineering.naive_loop import run_until_draft


def main() -> None:
    # Four prepared decisions extend the single step shown in Section 2.1.
    harness, model, ticket = make_demo()
    # The loop invokes the unchanged harness until a draft is returned.
    draft = run_until_draft(harness, ticket)
    print_results(harness.results)
    print(f"Model decisions: {len(model.requests)}")
    # [0, 1, 2, 3] shows that later requests receive earlier evidence.
    print(f"Prior observations per request: {[len(x.prior_observations) for x in harness.inputs]}")
    print(f"Draft category: {draft.category}")
    print(draft.customer_reply)
    print("Citations:")
    print("\n".join(draft.citations))
    print("Draft returned; no task verifier ran.")


if __name__ == "__main__":
    main()
