"""Run the Chapter 2 scenarios and save their execution traces.

This example runs the supported investigation, runaway execution,
and premature victory using the instrumented loop.

For each scenario, it records what happened during execution and
saves the events in a JSON Lines file. It also saves the requests
sent to the model so we can inspect what information was available
at each step.

The terminal displays a short summary, while the saved files
provide more detail for investigating the loop's behavior.
"""
import json
from dataclasses import asdict
from pathlib import Path

from demo_support import DemoStopped, make_demo
from loop_engineering.instrumented_loop import run_instrumented_loop
from loop_engineering.loop_state import LoopState


def main() -> None:
    # Create a folder to save the execution records.
    output = Path("traces")
    output.mkdir(exist_ok=True)
    for scenario in ("investigation", "repeat", "premature"):
        harness, model, ticket = make_demo(scenario)
        state = LoopState(ticket)
        events = []
        path = output / f"{scenario}.jsonl"
        print(f"Scenario: {scenario}")
        with path.open("w", encoding="utf-8") as handle:
            # Save each event to memory and to the trace file.
            def emit(event):
                events.append(event)
                handle.write(json.dumps(event, sort_keys=True) + "\n")
                handle.flush()
            try:
                run_instrumented_loop(harness, state, emit)
            except DemoStopped as exc:
                # Record that the demo guard stopped execution, not the loop.
                emit({"event": "demo_stopped", "completed_steps": state.iteration,
                      "reason": str(exc), "ticket_id": ticket.ticket_id})
        for event in events:
            if event["event"] == "step_finished":
                print(f"{event['iteration']}  {event['operation']} -> {event['result_kind']}"
                      f"  observations={event['observation_count']}")
            elif event["event"] in ("loop_returned", "demo_stopped"):
                print(f"{event['event']}: {event['reason']}")
        # Save the model requests to see what context it received at each step.
        (output / f"{scenario}_requests.json").write_text(
            json.dumps([asdict(x) for x in model.requests], indent=2), encoding="utf-8"
        )
        print()


if __name__ == "__main__":
    main()
