"""Climate record storage backed by an Appwrite TablesDB table.

Appwrite Functions have a read-only file system, so the JSON file used by
``storage.py`` cannot be written there. This module offers the same three
functions that ``web.py`` uses (``load_data``, ``add_record``, ``save_data``)
but keeps the records in a table. ``appwrite.py`` installs them in place of
the JSON versions when the Function runs with ``CLIMEGREEN_DATABASE_ID`` and
``CLIMEGREEN_TABLE_ID`` set.
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from .storage import ensure_record_identity, record_id, record_identity

Record = dict[str, Any]
logger = logging.getLogger(__name__)

MEASUREMENTS = ("temperature", "humidity", "wind", "rain")
PAGE_SIZE = 2000
WRITE_BATCH = 50


def row_id(record: Record) -> str:
    """Build a storage-safe row ID using the shared normalized identity."""
    return re.sub(r"[^a-z0-9._-]", "-", record_id(record))


def to_record(row: dict[str, Any]) -> Record:
    """Turn a table row into the record shape used by the web interface."""
    if hasattr(row, "to_dict"):  # The SDK returns rows as models
        row = row.to_dict()
    data = row.get("data", row)
    record = {"date": data["date"], "zone": data["zone"]}
    if data.get("region"):
        record["region"] = str(data["region"])
    for name in MEASUREMENTS:
        record[name] = float(data[name])
    if data.get("source"):
        record["source"] = str(data["source"])
    if data.get("observed_at"):
        record["observed_at"] = str(data["observed_at"])
    ensure_record_identity(record)
    return record


def _query(method: str, values: list[Any], attribute: str | None = None) -> str:
    """Build a query in the JSON form the Appwrite SDKs send."""
    query: dict[str, Any] = {"method": method}
    if attribute is not None:
        query["attribute"] = attribute
    query["values"] = values
    return json.dumps(query, separators=(",", ":"))


class TableStorage:
    """Same contract as ``storage.load_data``, ``add_record`` and ``save_data``."""

    def __init__(self, tables: Any, database_id: str, table_id: str) -> None:
        self._tables = tables
        self._database_id = database_id
        self._table_id = table_id
        self._pending: Record | None = None

    def _list(self, queries: list[str] | None = None) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        while True:
            page = self._tables.list_rows(
                database_id=self._database_id, table_id=self._table_id, queries=queries
            )
            rows.extend(page.rows)
            if queries is not None or len(rows) >= page.total or not page.rows:
                return rows
            queries = [_query("limit", [PAGE_SIZE]), _query("offset", [len(rows)])]

    def _upsert(self, records: list[Record]) -> None:
        for start in range(0, len(records), WRITE_BATCH):
            chunk = records[start:start + WRITE_BATCH]
            prepared = [
                ensure_record_identity(record.copy())
                for record in chunk
            ]
            self._tables.upsert_rows(
                database_id=self._database_id,
                table_id=self._table_id,
                rows=[
                    {"$id": row_id(record), **record}
                    for record in prepared
                ],
            )
        logger.info(
            "Registros guardados en Appwrite",
            extra={
                "context": {
                    "database_id": self._database_id,
                    "table_id": self._table_id,
                    "records": len(records),
                }
            },
        )

    def _seed(self, json_path: str | Path | None) -> list[Record]:
        """Load the dataset generated at build time when the table is empty."""
        records = []
        if json_path and Path(json_path).is_file():
            records = json.loads(Path(json_path).read_text(encoding="utf-8"))
        records = [
            ensure_record_identity(record.copy())
            for record in records
        ]
        if records:
            self._upsert(records)
        return records

    def load_data(self, json_path: str | Path | None = None) -> list[Record]:
        """Return every record in the table, seeding it from ``json_path`` if empty."""
        rows = self._list()
        if not rows:
            records = self._seed(json_path)
        else:
            records = [to_record(row) for row in rows]
        logger.info(
            "Datos cargados desde Appwrite",
            extra={
                "context": {
                    "database_id": self._database_id,
                    "table_id": self._table_id,
                    "records": len(records),
                }
            },
        )
        return records

    def add_record(self, data: list[Record], record: Record) -> bool:
        """Accept unless the same date, zone, region and source exist."""
        identity = record_identity(record)
        if any(record_identity(existing) == identity for existing in data):
            return False
        source = record.get("source") or "manual"
        region = record.get("region")
        queries = [
            _query("equal", [record["date"]], "date"),
            _query("equal", [record["zone"]], "zone"),
        ]
        if region:
            queries.append(_query("equal", [region], "region"))
        if source != "manual":
            queries.append(_query("equal", [source], "source"))
        matches = self._list(queries)
        ensure_record_identity(record)
        self._pending = None if matches else record
        return not matches

    def save_data(self, json_path: str | Path | None, data: list[Record]) -> None:
        """Store the record accepted by the last ``add_record`` call."""
        if self._pending is not None:
            self._upsert([self._pending])
            self._pending = None


_request_key: str | None = None


def set_request_key(key: str | None) -> None:
    """Remember the ephemeral API key Appwrite sends with each request."""
    global _request_key
    _request_key = key or _request_key


def _tables_factory() -> Any:
    """Create the TablesDB service with the Function's own credentials."""
    from appwrite.client import Client
    from appwrite.services.tables_db import TablesDB

    client = (
        Client()
        .set_endpoint(os.environ["APPWRITE_FUNCTION_API_ENDPOINT"])
        .set_project(os.environ["APPWRITE_FUNCTION_PROJECT_ID"])
        .set_key(os.environ.get("APPWRITE_FUNCTION_KEY") or _request_key or "")
    )
    return TablesDB(client)


class LazyTables:
    """Service proxy that builds a fresh client on every call.

    The ephemeral API key changes with each execution, so the client must not
    be reused between requests.
    """

    def __init__(self, factory: Any) -> None:
        self._factory = factory

    def __getattr__(self, name: str) -> Any:
        return getattr(self._factory(), name)


def table_storage() -> TableStorage | None:
    """Build the table storage from the Function environment, or ``None`` locally."""
    database_id = os.environ.get("CLIMEGREEN_DATABASE_ID")
    table_id = os.environ.get("CLIMEGREEN_TABLE_ID")
    if not database_id or not table_id:
        return None
    return TableStorage(LazyTables(_tables_factory), database_id, table_id)


def install(web_module: Any, storage: TableStorage | None = None) -> TableStorage | None:
    """Make ``web_module`` use the table instead of the JSON file."""
    storage = storage if storage is not None else table_storage()
    if storage is not None:
        web_module.load_data = storage.load_data
        web_module.add_record = storage.add_record
        web_module.save_data = storage.save_data
    else:
        logger.warning(
            "Persistencia Appwrite no disponible; se usa almacenamiento local",
        )
    return storage
