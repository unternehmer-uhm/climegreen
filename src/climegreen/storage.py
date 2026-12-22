"""JSON persistence helpers for climate records."""

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

Record = dict[str, Any]


def load_data(json_path: str | Path) -> list[Record]:
    """Load a list of records from JSON, returning an empty list on bad input."""
    path = Path(json_path)
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, list) or not all(
            isinstance(item, dict) for item in data
        ):
            raise ValueError("JSON must contain a list of objects")
        return data
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Warning: could not load data: {error}")
        return []


def save_data(json_path: str | Path, data: list[Record]) -> None:
    """Save records atomically and keep a backup of the previous file."""
    path = Path(json_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as file:
            temporary = Path(file.name)
            json.dump(data, file, indent=4, ensure_ascii=False, allow_nan=False)
            file.write("\n")
        if path.exists():
            shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def add_record(data: list[Record], record: Record) -> bool:
    """Add a record unless the same date, zone and source already exist."""
    source = record.get("source") or "manual"
    if any(
        existing.get("date") == record.get("date")
        and existing.get("zone") == record.get("zone")
        and (existing.get("source") or "manual") == source
        for existing in data
    ):
        return False
    data.append(record)
    return True


def upsert_record(data: list[Record], record: Record) -> bool:
    """Insert or replace a record with the same date, zone and source."""
    source = record.get("source") or "manual"
    for index, existing in enumerate(data):
        if (
            existing.get("date") == record.get("date")
            and existing.get("zone") == record.get("zone")
            and (existing.get("source") or "manual") == source
        ):
            if existing == record:
                return False
            data[index] = record
            return True
    data.append(record)
    return True


def filter_by_zone(data: list[Record], zone: str | None = None) -> list[Record]:
    """Return records for zone, or all records when zone is empty or ``All``."""
    if not zone or zone.casefold() in {"all", "todas"}:
        return list(data)
    return [record for record in data if record.get("zone") == zone]
