"""Load the fictional DataBridge tickets and sync run data.

This file reads the JSON files used by our support agent examples.
It gives the rest of the application a simple way to access tickets
and sync run records without dealing with file paths directly.

The store only reads data. It does not run support investigations,
check customer permissions, or modify records.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from loop_engineering.types import Ticket

SAFE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


class DataBridgeStore:
    """Load support tickets and sync run records from local JSON files.

    The examples use this store to read the ticket and product data.
    It checks identifiers before using them to locate files and
    returns the requested information to the caller.
    """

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
