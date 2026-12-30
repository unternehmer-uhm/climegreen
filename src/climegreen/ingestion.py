"""Automatic weather ingestion and normalization."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from .alerts import evaluate_record, log_alerted_record
from .api_client import ApiClient, ApiConfigurationError, ApiError
from .config import (
    JSON_PATH,
    PROJECT_CONFIG_PATH,
    VALID_ZONES,
    load_project_config,
)
from .forecast import fetch_current_forecasts, fetch_historical_records
from .storage import load_data, record_identity, save_data, upsert_record
from .territories import (
    TerritoryConfigurationError,
    get_configured_territories,
)
from .validations import (
    validate_humidity,
    validate_rain,
    validate_temperature,
    validate_wind,
    validate_zone,
)

logger = logging.getLogger(__name__)


def _mean(values: list[float]) -> float:
    """Return the arithmetic mean of a non-empty list."""
    return round(sum(values) / len(values), 2)


def normalize_ingestion_rows(
    rows: list[dict[str, Any]],
    source: str = "open-meteo",
) -> list[dict[str, Any]]:
    """Normalize territory readings into one validated record per zone."""
    grouped: dict[
        tuple[str, str],
        dict[str, list[float]],
    ] = {}
    observed_times: dict[tuple[str, str], set[str]] = {}
    skipped = {
        "invalid_zone": 0,
        "invalid_numeric": 0,
        "incomplete": 0,
        "missing_time": 0,
        "invalid_date": 0,
        "invalid_range": 0,
    }

    for row in rows:
        zone = str(row.get("zone", "")).strip()
        if not validate_zone(zone, VALID_ZONES):
            skipped["invalid_zone"] += 1
            continue
        region = str(row.get("territory", "")).strip() or zone
        key = (zone, region)
        bucket = grouped.setdefault(
            key,
            {"temperature": [], "humidity": [], "wind": [], "rain": []},
        )
        for target, api_field in (
            ("temperature", "temperature"),
            ("humidity", "humidity"),
            ("wind", "wind_speed"),
            ("rain", "rain"),
        ):
            value = row.get(api_field)
            if value is not None:
                try:
                    bucket[target].append(float(value))
                except (TypeError, ValueError):
                    skipped["invalid_numeric"] += 1
                    continue
        observed_at = str(row.get("time", "")).strip()
        if observed_at:
            observed_times.setdefault(key, set()).add(observed_at)

    records: list[dict[str, Any]] = []
    for (zone, region), values in grouped.items():
        if not all(values[field] for field in ("temperature", "humidity", "wind")):
            skipped["incomplete"] += 1
            continue
        rain_values = values["rain"]
        record: dict[str, Any] = {
            "zone": zone,
            "region": region,
            "temperature": _mean(values["temperature"]),
            "humidity": _mean(values["humidity"]),
            "wind": _mean(values["wind"]),
            "rain": _mean(rain_values) if rain_values else 0.0,
            "source": source,
        }
        times = observed_times.get((zone, region), set())
        observed_at = sorted(times)[-1] if times else ""
        if not observed_at:
            skipped["missing_time"] += 1
            continue
        try:
            record["date"] = datetime.strptime(
                observed_at[:10], "%Y-%m-%d"
            ).strftime("%d/%m/%Y")
            record["observed_at"] = observed_at
        except ValueError:
            skipped["invalid_date"] += 1
            continue

        if not (
            validate_temperature(record["temperature"])
            and validate_humidity(record["humidity"])
            and validate_wind(record["wind"])
            and validate_rain(record["rain"])
        ):
            skipped["invalid_range"] += 1
            continue
        records.append(record)
    logger.info(
        "Normalización de ingesta completada",
        extra={
            "context": {
                "source": source,
                "rows": len(rows),
                "normalized_records": len(records),
                **skipped,
            }
        },
    )
    return records


def ingest_current_weather(
    json_path: str | Path = JSON_PATH,
    client: ApiClient | None = None,
    config_path: str | Path = PROJECT_CONFIG_PATH,
) -> dict[str, Any]:
    """Fetch and persist weather from the current instant for configured zones."""
    source = "open-meteo"
    try:
        project_config = load_project_config(config_path)
        source = str(project_config["ingestion"]["source"]).strip() or "open-meteo"
        territories = get_configured_territories()
        logger.info(
            "Iniciando ingesta automática instantánea",
            extra={
                "context": {
                    "source": source,
                    "territories": len(territories),
                    "range": "instant",
                }
            },
        )
        rows = fetch_current_forecasts(client, territories=territories)
        records = normalize_ingestion_rows(rows, source=source)
        if not records:
            raise ApiError(
                "No se pudieron normalizar registros válidos de Open-Meteo"
            )
    except (
        ApiConfigurationError,
        ApiError,
        TerritoryConfigurationError,
        OSError,
        ValueError,
    ) as error:
        cached = [
            record
            for record in load_data(json_path)
            if (record.get("source") or "manual") == source
        ]
        logger.warning(
            "Ingesta automática instantánea fallida; se utiliza caché local",
            extra={
                "context": {
                    "source": source,
                    "range": "instant",
                    "cached_records": len(cached),
                    "error": str(error),
                }
            },
        )
        return {
            "source": source,
            "range": "instant",
            "inserted": 0,
            "updated": 0,
            "unchanged": 0,
            "records": cached,
            "status": "cache",
            "error": str(error),
        }

    data = load_data(json_path)
    inserted = 0
    updated = 0
    for record in records:
        same_reading = any(
            record_identity(item) == record_identity(record)
            for item in data
        )
        if upsert_record(data, record):
            if same_reading:
                updated += 1
            else:
                inserted += 1
    save_data(json_path, data)
    for record in records:
        alerts = evaluate_record(record)
        log_alerted_record(record, alerts, "ingestion")
    logger.info(
        "Ingesta automática instantánea completada",
        extra={
            "context": {
                "source": source,
                "range": "instant",
                "inserted": inserted,
                "updated": updated,
                "unchanged": len(records) - inserted - updated,
                "persisted_records": len(data),
            }
        },
    )
    return {
        "source": source,
        "range": "instant",
        "inserted": inserted,
        "updated": updated,
        "unchanged": len(records) - inserted - updated,
        "records": records,
        "status": "updated",
        "error": None,
    }


def ingest_historical_weather(
    json_path: str | Path = JSON_PATH,
    client: ApiClient | None = None,
    config_path: str | Path = PROJECT_CONFIG_PATH,
) -> dict[str, Any]:
    """Fetch 90 days of historical weather and persist it as cache."""
    source = "open-meteo"
    try:
        project_config = load_project_config(config_path)
        source = str(project_config["ingestion"]["source"]).strip() or "open-meteo"
        territories = get_configured_territories()
        logger.info(
            "Iniciando ingesta histórica",
            extra={
                "context": {
                    "source": source,
                    "territories": len(territories),
                    "days": 90,
                }
            },
        )
        records = fetch_historical_records(client, territories=territories)
        if not records:
            raise ApiError(
                "No se recibieron registros históricos de Open-Meteo"
            )
        for record in records:
            record["source"] = source
    except (
        ApiConfigurationError,
        ApiError,
        TerritoryConfigurationError,
        OSError,
        ValueError,
    ) as error:
        cached = [
            record
            for record in load_data(json_path)
            if (record.get("source") or "manual") == source
        ]
        logger.warning(
            "Ingesta histórica fallida; se utiliza caché local",
            extra={
                "context": {
                    "source": source,
                    "cached_records": len(cached),
                    "error": str(error),
                }
            },
        )
        return {
            "source": source,
            "inserted": 0,
            "updated": 0,
            "unchanged": 0,
            "records": cached,
            "status": "cache",
            "error": str(error),
        }

    data = load_data(json_path)
    inserted = 0
    updated = 0
    unchanged = 0
    for record in records:
        existing = any(
            record_identity(item) == record_identity(record)
            for item in data
        )
        if upsert_record(data, record):
            updated += 1 if existing else 0
            inserted += 1 if not existing else 0
        else:
            unchanged += 1
    save_data(json_path, data)
    logger.info(
        "Ingesta histórica completada",
        extra={
            "context": {
                "source": source,
                "inserted": inserted,
                "updated": updated,
                "unchanged": unchanged,
                "persisted_records": len(data),
            }
        },
    )
    return {
        "source": source,
        "inserted": inserted,
        "updated": updated,
        "unchanged": unchanged,
        "records": records,
        "status": "updated",
        "error": None,
    }
