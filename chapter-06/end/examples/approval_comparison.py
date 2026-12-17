"""Compare human approval decisions and the resulting repair outcomes.

Chapter 6, Section 6.2. Scripted decisions isolate execution behavior;
this experiment does not measure live-model or human judgment quality.
"""
import json
import shutil
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from loop_engineering.approval import ApprovalPolicy, ApprovalResponse, REPAIR_ACTION
from loop_engineering.budget import BudgetSpec
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.loop_contract import LoopContract
from loop_engineering.loop_controller import run_budgeted_loop
from loop_engineering.task_spec import CompletionRequirement, TaskSpec
from loop_engineering.types import (
    AcceptanceDecision, ClaimSupportDecision, DraftDecision, DraftResponse,
    RequirementJudgment, ToolCall,
)

ROOT = Path(__file__).resolve().parents[1] / "data" / "scenarios" / "approval"


def compare() -> dict:
    """Run the same proposed repair under four controlled conditions."""
    cases = (
        ("approved", "APPROVED", False),
        ("rejected", "REJECTED", False),
        ("unavailable", "UNAVAILABLE", False),
        ("approved_partial_repair", "APPROVED", True),
    )
    rows = []
    for case_id, decision, invalid_date in cases:
        with TemporaryDirectory() as directory:
            root = Path(directory) / "approval"
            shutil.copytree(ROOT, root)
            if invalid_date:
                # Keep approval positive, but introduce a problem the mapping cannot fix.
                path = root / "product" / "run_002.json"
                data = json.loads(path.read_text(encoding="utf-8"))
                data["records"][0]["fields"]["signup_date"] = "invalid"
                path.write_text(json.dumps(data), encoding="utf-8")

            store = DataBridgeStore(root)
            ticket = store.load_ticket("DB-002")
            spec = TaskSpec(ticket.customer_request, (
                CompletionRequirement("R1", "Explain the correction and synchronization outcome"),
            ))
            # Keep the maker's proposed actions and reply identical in all four cases.
            maker = ScriptedLanguageModel([
                ToolCall("inspect_sync_run", {"run_id": ticket.sync_run_id}),
                ToolCall(REPAIR_ACTION, {
                    "run_id": ticket.sync_run_id, "source_field": "signup_date",
                }),
                DraftDecision(DraftResponse(
                    "MAPPING_CONFIGURATION",
                    "The missing signup_date mapping was corrected and both rejected records synchronized.",
                    ("field-mapping-rules#required-mapping",),
                )),
            ])
            claim = ScriptedLanguageModel([ClaimSupportDecision("PASS", "Supported")])
            acceptance = ScriptedLanguageModel([AcceptanceDecision((
                RequirementJudgment("R1", "PASS", "Satisfied"),
            ))])

            def human(request):
                # The application supplies this decision, not the model.
                return ApprovalResponse(request, decision)

            state = run_budgeted_loop(
                LoopContract(spec, BudgetSpec(3), approval=ApprovalPolicy(True)),
                ticket, store, maker, claim, acceptance,
                human_approval=human,
            )
            # Report observed execution rather than inferring it from approval.
            repair_observations = [
                obs.data for obs in state.observations if obs.source == REPAIR_ACTION
            ]
            result = repair_observations[-1] if repair_observations else None
            rows.append({
                "case_id": case_id,
                "approval_requests": [asdict(r) for r in state.approval_requests],
                "approval_responses": [asdict(r) for r in state.approval_responses],
                "repair_executed": result is not None,
                "post_repair_state": result,
                "records_synchronized": (
                    sum(r["status"] == "SUCCEEDED" for r in result["records"])
                    if result is not None else 0
                ),
                "completion": asdict(state.completion) if state.completion else None,
                "complete": state.completion.complete if state.completion else False,
                "stopping": asdict(state.stopping),
                "iterations": state.resources.iterations_started,
                "model_calls_by_role": {
                    "maker": len(maker.requests),
                    "claim_support": len(claim.requests),
                    "acceptance": len(acceptance.requests),
                },
            })
    return {
        "experiment": "Chapter 6 approval comparison",
        "mode": "scripted model decisions, scripted human responses, simulated repair",
        "ticket_id": "DB-002",
        "cases": rows,
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
