"""JSON persistence helpers for climate records."""

import json
import logging
import shutil
import tempfile
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

Record = dict[str, Any]
logger = logging.getLogger(__name__)

DATE_FORMATS = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y")


def _normalize_identity_component(value: object) -> str:
    """Normalize one identity component for stable comparisons."""
    text = unicodedata.normalize("NFKD", str(value).strip())
    text = "".join(character for character in text if not unicodedata.combining(character))
    text = text.casefold().replace(" ", "-")
    return "".join(
        character
        for character in text
        if character.isalnum() or character in "-_"
    )


def _normalize_identity_date(value: object) -> str:
    """Return an ISO date for identity, or a normalized fallback."""
    text = str(value).strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return _normalize_identity_component(text)


def record_identity(record: Record) -> str:
    """Build the normalized identity for a climate record."""
    date = _normalize_identity_date(record.get("date", ""))
    zone = _normalize_identity_component(record.get("zone", ""))
    region = _normalize_identity_component(record.get("region", ""))
    source = _normalize_identity_component(record.get("source") or "manual")
    components = [date, zone]
    if region:
        components.append(region)
    components.append(source)
    observed_at = str(record.get("observed_at", "")).strip()
    if source != "manual" and observed_at:
        components.append(_normalize_identity_component(observed_at))
    return "|".join(components)


def record_id(record: Record) -> str:
    """Build a storage-safe ID from the normalized record identity."""
    return record_identity(record).replace("|", "_")


def ensure_record_identity(record: Record) -> Record:
    """Recalculate and store the identity without replacing separate fields."""
    record["record_key"] = record_identity(record)
    return record


def migrate_legacy_record(record: Record) -> Record:
    """Recalculate legacy identity without changing source lineage."""
    return ensure_record_identity(record.copy())


def load_data(json_path: str | Path) -> list[Record]:
    """Load records from JSON, returning an empty list only when the file is absent."""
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
        return [migrate_legacy_record(record) for record in data]
    except (OSError, ValueError, UnicodeDecodeError) as error:
        logger.warning(
            "No se pudo cargar el archivo JSON",
            extra={
                "context": {
                    "json_path": str(path),
                    "error": str(error),
                }
            },
        )
        raise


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
            prepared_data = [migrate_legacy_record(record) for record in data]
            json.dump(
                prepared_data,
                file,
                indent=4,
                ensure_ascii=False,
                allow_nan=False,
            )
            file.write("\n")
        if path.exists():
            shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
        temporary.replace(path)
        logger.info(
            "Datos JSON guardados",
            extra={
                "context": {
                    "json_path": str(path),
                    "records": len(data),
                }
            },
        )
    except (OSError, TypeError, ValueError) as error:
        logger.exception(
            "No se pudo guardar el archivo JSON",
            extra={
                "context": {
                    "json_path": str(path),
                    "error": str(error),
                }
            },
        )
        raise
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def add_record(data: list[Record], record: Record) -> bool:
    """Add a record unless the same date, zone, region and source exist."""
    identity = record_identity(record)
    for existing in data:
        ensure_record_identity(existing)
        if record_identity(existing) == identity:
            return False
    ensure_record_identity(record)
    data.append(record)
    return True


def upsert_record(data: list[Record], record: Record) -> bool:
    """Insert or replace a record by normalized identity."""
    identity = record_identity(record)
    for index, existing in enumerate(data):
        if record_identity(existing) != identity:
            continue
        ensure_record_identity(existing)
        ensure_record_identity(record)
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
