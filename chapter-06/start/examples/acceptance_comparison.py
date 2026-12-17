"""Compare factual verification with task completion.

Use identical drafts and scripted judgments to demonstrate staged evaluation,
not to measure a live model's semantic accuracy.

Chapter 5, Section 5.2.
"""
import json
from dataclasses import asdict

from examples.defining_done import ROOT, evaluate
from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.task_specs import sync_explanation_spec
from loop_engineering.llm.fake import ScriptedLanguageModel
from loop_engineering.task_completion import evaluate_completion
from loop_engineering.types import (
    AcceptanceDecision, ClaimSupportDecision, DraftResponse, RequirementJudgment,
)


def compare() -> dict:
    """Evaluate the same three drafts with both verification and acceptance."""
    store = DataBridgeStore(ROOT / "data")
    ticket = store.load_ticket("DB-001")
    spec = sync_explanation_spec(ticket)
    # Reuse the baseline drafts and reference labels for a controlled comparison.
    cases = evaluate()["cases"]
    scripted_findings = {
        "generic_statement": (
            ("FAIL", "Does not identify the run or outcome"),
            ("FAIL", "Does not account for missing records"),
            ("FAIL", "Does not explain the rejection cause"),
            ("INCONCLUSIVE", "No causal explanation to compare with the category"),
        ),
        "incomplete_explanation": (
            ("PASS", "Identifies the run and outcome"),
            ("FAIL", "Does not identify the rejected records"),
            ("FAIL", "Does not explain the rejection cause"),
            ("INCONCLUSIVE", "No causal explanation to compare with the category"),
        ),
        "complete_explanation": (
            ("PASS", "Identifies the run and outcome"),
            ("PASS", "Accounts for missing records and identifies them"),
            ("PASS", "Explains rejection using run evidence and documentation"),
            ("PASS", "Explanation agrees with the source-data category"),
        ),
    }
    rows = []
    for case in cases:
        draft_data = case["draft"]
        draft = DraftResponse(
            draft_data["category"], draft_data["customer_reply"],
            tuple(draft_data["citations"]),
        )
        decision = AcceptanceDecision(tuple(
            RequirementJudgment(req.requirement_id, status, finding)
            for req, (status, finding) in zip(
                spec.completion_requirements, scripted_findings[case["case_id"]], strict=True
            )
        ))
        claim = ScriptedLanguageModel([ClaimSupportDecision("PASS", "Claims supported")])
        acceptance = ScriptedLanguageModel([decision])
        result = evaluate_completion(spec, draft, ticket, store, claim, acceptance)
        rows.append({
            "case_id": case["case_id"],
            "verification_pass": result.verification.all_checks_pass,
            "acceptance_report": asdict(result.acceptance) if result.acceptance else None,
            "complete": result.complete,
            "reference_acceptable": case["reference_acceptable"],
            "claim_judge_calls": len(claim.requests),
            "acceptance_judge_calls": len(acceptance.requests),
        })
    return {
        "mode": "scripted demonstration, not live-model evaluation",
        "cases": rows,
    }


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
