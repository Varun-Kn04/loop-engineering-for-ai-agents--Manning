"""Simulate a narrowly scoped mapping repair without changing run fixtures.

Chapter 6, Section 6.2. The harness enforces authorization before calling
this backend.
"""
from copy import deepcopy
from datetime import date
from typing import Any

from loop_engineering.types import Ticket
from loop_engineering.verification import VerificationResult

from loop_engineering.databridge.store import DataBridgeStore
from loop_engineering.databridge.tools import ToolAccessDenied, ToolError


class MappingRepairSimulation:
    """Keep simulated repair state separate from historical run evidence."""

    def __init__(self, store: DataBridgeStore) -> None:
        self.store = store
        # Retain simulated changes without rewriting historical fixture files.
        self._results: dict[str, dict[str, Any]] = {}

    def inspect_result(self, *, run_id: str, customer_scope: str) -> dict[str, Any]:
        original = self.store.load_run(run_id)
        if original["customer_scope"] != customer_scope:
            raise ToolAccessDenied("run is outside the trusted customer scope")
        # Return a copy so callers cannot mutate the stored result through inspection.
        return deepcopy(self._results.get(run_id, original))

    def correct_mapping_and_resync(
        self, *, run_id: str, customer_scope: str, source_field: str
    ) -> None:
        """Simulate the supported repair; callers must enforce authorization."""
        run = self.inspect_result(run_id=run_id, customer_scope=customer_scope)
        if run["mapping"]["status"] != "INVALID" or run["mapping"]["fields"]:
            raise ToolError("simulation requires a missing mapping")
        if source_field != "signup_date":
            raise ToolError("unsupported source field for this repair scenario")

        # Only the supported missing-mapping failure is eligible for this repair.
        records = run["records"]
        if not records or any(
            record["status"] != "FAILED"
            or (record.get("failure") or {}).get("type") != "MAPPING_FAILURE"
            or (record.get("failure") or {}).get("field") != "signup_date"
            for record in records
        ):
            raise ToolError("simulation requires records rejected for missing signup mapping")

        run["mapping"] = {
            "status": "VALID",
            "fields": {"signup_date": source_field},
        }
        # Correcting the mapping does not guarantee that source values are valid.
        for record in records:
            value = record["fields"].get(source_field)
            try:
                if not isinstance(value, str):
                    raise ValueError("missing date")
                date.fromisoformat(value)
            except ValueError:
                record["failure"] = {"type": "DATA_VALIDATION", "field": "signup_date"}
            else:
                record["status"] = "SUCCEEDED"
                record["failure"] = None

        # Derive the outcome from record state rather than assuming repair success.
        succeeded = sum(record["status"] == "SUCCEEDED" for record in records)
        run["outcome"] = (
            "SUCCESS" if succeeded == len(records)
            else "PARTIAL" if succeeded else "FAILED"
        )
        self._results[run_id] = run


def verify_repair(
    simulation: MappingRepairSimulation, ticket: Ticket
) -> VerificationResult:
    """Check resulting state against the original rejected record identities."""
    if not ticket.sync_run_id:
        return VerificationResult("INCONCLUSIVE", "Trusted run reference unavailable")
    try:
        original = simulation.store.load_run(ticket.sync_run_id)
        result = simulation.inspect_result(
            run_id=ticket.sync_run_id, customer_scope=ticket.customer_scope,
        )
        expected = {
            r["record_id"] for r in original["records"] if r["status"] == "FAILED"
        }
        actual = {r["record_id"]: r for r in result["records"]}
        # Verify the intended mapping and every originally rejected record.
        if (
            expected
            and result["mapping"]["status"] == "VALID"
            and result["mapping"]["fields"] == {"signup_date": "signup_date"}
            and result["outcome"] == "SUCCESS"
            and expected <= actual.keys()
            and all(actual[r]["status"] == "SUCCEEDED" and not actual[r]["failure"]
                    for r in expected)
        ):
            return VerificationResult("PASS", "Mapping corrected and rejected records synchronized")
        return VerificationResult("FAIL", "Required repair outcome not established")
    except (OSError, ValueError, KeyError, TypeError):
        return VerificationResult("INCONCLUSIVE", "Trusted repair evidence unavailable")
