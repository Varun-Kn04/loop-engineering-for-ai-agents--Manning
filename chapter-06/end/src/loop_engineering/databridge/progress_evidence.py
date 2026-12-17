"""Identify evidence in DataBridge tool observations.

Ignore search metadata and observations about unrelated runs. Exact
identity measures novelty, not relevance. Historical run records remain
unchanged; simulated repair results and human answers can add evidence.

Chapters 5 and 6.
"""
import json

from loop_engineering.types import Observation, Ticket


def _identity(source: str, data: dict) -> str:
    """Canonicalize JSON object keys for exact evidence comparison."""
    return json.dumps({"source": source, "data": data}, sort_keys=True)


def evidence_identities(ticket: Ticket, observation: Observation) -> tuple[str, ...]:
    """Identify the task's run evidence and individual documentation sections."""
    data = observation.data
    source = observation.source
    if source in ("inspect_sync_run", "inspect_rejected_records"):
        if not ticket.sync_run_id or data.get("run_id") != ticket.sync_run_id:
            return ()
        if source == "inspect_sync_run":
            return (_identity(source, data),)
        # Individual rejected records avoid treating a reordered list as novel.
        return tuple(sorted({
            _identity(source, {"run_id": ticket.sync_run_id, "record": record})
            for record in data["rejected_records"]
        }))
    if source in ("correct_mapping_and_resync", "human_clarification"):
        if data.get("run_id") != ticket.sync_run_id:
            return ()
        # A repair result or validated human answer can add new task evidence.
        return (_identity(source, data),)
    if source == "search_documentation":
        # Search wording, score and match order describe retrieval, not evidence.
        return tuple(sorted({
            _identity(source, {"citation": match["citation"], "text": match["text"]})
            for match in data["matches"]
        }))
    return ()
