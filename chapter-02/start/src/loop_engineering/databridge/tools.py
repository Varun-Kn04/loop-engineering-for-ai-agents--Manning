"""Provide read-only tools for investigating DataBridge support issues.

This file contains the tools used to inspect sync runs, examine rejected
records, and search product documentation.

The harness calls these tools after checking the agent's proposed action.
Each tool returns an Observation that the agent can use in its next step.

These tools only read information. They do not modify records, rerun
synchronizations, or decide whether the investigation is complete.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.types import Observation


class ToolError(ValueError):
    pass


class DataBridgeTools:
    """Read DataBridge information needed for a support investigation.

    The inspection tools check that the requested run belongs to the
    customer associated with the ticket. Documentation searches return
    matching sections with citation references.

    Each operation returns an Observation with the information found.
    """

    def __init__(self, store: DataBridgeStore) -> None:
        self.store = store

    def inspect_sync_run(
        self, *, run_id: str, customer_scope: str
    ) -> Observation:
        run = self._scoped_run(run_id, customer_scope)
        records = run["records"]
        succeeded = sum(
            record["status"] == "SUCCEEDED" for record in records
        )
        failed = sum(record["status"] == "FAILED" for record in records)
        return Observation(
            source="inspect_sync_run",
            data={
                "run_id": run["run_id"],
                "outcome": run["outcome"],
                "processed": len(records),
                "succeeded": succeeded,
                "failed": failed,
            },
        )

    def inspect_rejected_records(
        self, *, run_id: str, customer_scope: str
    ) -> Observation:
        run = self._scoped_run(run_id, customer_scope)
        rejected = [
            {
                "record_id": record["record_id"],
                "fields": record["fields"],
                "failure": record["failure"],
            }
            for record in run["records"]
            if record["status"] == "FAILED"
        ]
        return Observation(
            source="inspect_rejected_records",
            data={"run_id": run_id, "rejected_records": rejected},
        )

    def search_documentation(self, *, query: str) -> Observation:
        query_terms = {
            term.lower()
            for term in re.findall(r"[A-Za-z0-9_-]+", query)
        }
        matches: list[dict[str, Any]] = []

        # Search only reader-visible product documentation. Golden references
        # live elsewhere and are deliberately unavailable to the agent.
        docs_dir = self.store.data_root / "docs"
        for path in sorted(docs_dir.glob("*.md")):
            matches.extend(self._search_document(path, query_terms))
        matches.sort(key=lambda item: (-item["score"], item["citation"]))
        return Observation(
            source="search_documentation",
            data={"query": query, "matches": matches[:5]},
        )

    def _scoped_run(
        self, run_id: str, customer_scope: str
    ) -> dict[str, Any]:
        run = self.store.load_run(run_id)

        # Scope comes from the trusted ticket, not from model-proposed
        # arguments. A valid tool call still cannot cross customer boundaries.
        if run["customer_scope"] != customer_scope:
            raise ToolError("run is outside the trusted customer scope")
        return run

    @staticmethod
    def _search_document(
        path: Path, query_terms: set[str]
    ) -> list[dict[str, Any]]:
        text = path.read_text(encoding="utf-8")
        document_id = path.stem
        sections = re.split(r"(?m)^## ", text)
        matches: list[dict[str, Any]] = []
        for section in sections[1:]:
            heading, _, body = section.partition("\n")
            section_id, _, title = heading.partition(" ")
            haystack = f"{title} {body}".lower()
            score = sum(term in haystack for term in query_terms)
            if score:
                matches.append(
                    {
                        "citation": f"{document_id}#{section_id}",
                        "title": title.strip(),
                        "text": body.strip(),
                        "score": score,
                    }
                )
        return matches
