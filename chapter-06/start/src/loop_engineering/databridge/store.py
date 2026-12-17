"""Load fictional DataBridge tickets and synchronization records.

Validate identifiers before resolving local JSON paths. Customer access
checks belong to the tools rather than the store.

Chapter 1.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from loop_engineering.types import Ticket

SAFE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


class DataBridgeStore:
    """Load ticket and run fixtures using validated identifiers."""

    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root

    def load_ticket(self, ticket_id: str) -> Ticket:
        self._validate_id(ticket_id, "ticket_id")
        path = self.data_root / "tickets" / f"{ticket_id}.json"
        data = self._read_json(path)
        return Ticket(
            ticket_id=data["ticket_id"],
            customer_scope=data["customer_scope"],
            customer_request=data["customer_request"],
            sync_run_id=data.get("sync_run_id"),
        )

    def load_run(self, run_id: str) -> dict[str, Any]:
        # Model-proposed identifiers are validated before they become paths.
        self._validate_id(run_id, "run_id")
        path = self.data_root / "product" / f"{run_id}.json"
        if not path.exists():
            raise ValueError(f"unknown run_id: {run_id}")
        return self._read_json(path)

    @staticmethod
    def _validate_id(value: str, name: str) -> None:
        if not SAFE_ID_PATTERN.fullmatch(value):
            raise ValueError(f"{name} contains invalid characters")

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
