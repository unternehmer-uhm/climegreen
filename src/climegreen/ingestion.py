"""Automatic weather ingestion and normalization."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from .api_client import ApiClient, ApiConfigurationError, ApiError
from .config import JSON_PATH, PROJECT_CONFIG_PATH, load_project_config
from .forecast import fetch_current_forecasts
from .storage import load_data, save_data, upsert_record
from .territories import (
    TerritoryConfigurationError,
    get_configured_territories,
)
from .validations import (
    validate_humidity,
    validate_rain,
    validate_temperature,
    validate_wind,
)


def _mean(values: list[float]) -> float:
    """Return the arithmetic mean of a non-empty list."""
    return round(sum(values) / len(values), 2)


def normalize_ingestion_rows(
    rows: list[dict[str, Any]],
    source: str = "open-meteo",
) -> list[dict[str, Any]]:
    """Normalize territory readings into one validated record per zone."""
    grouped: dict[str, dict[str, list[float]]] = {}
    observed_times: dict[str, set[str]] = {}

    for row in rows:
        zone = str(row.get("zone", "")).strip()
        if not zone:
            continue
        bucket = grouped.setdefault(
            zone,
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
                    continue
        observed_at = str(row.get("time", "")).strip()
        if observed_at:
            observed_times.setdefault(zone, set()).add(observed_at)

    records: list[dict[str, Any]] = []
    for zone, values in grouped.items():
        if not all(values[field] for field in ("temperature", "humidity", "wind")):
            continue
        rain_values = values["rain"]
        record: dict[str, Any] = {
            "zone": zone,
            "temperature": _mean(values["temperature"]),
            "humidity": _mean(values["humidity"]),
            "wind": _mean(values["wind"]),
            "rain": _mean(rain_values) if rain_values else 0.0,
            "source": source,
        }
        times = observed_times.get(zone, set())
        observed_at = sorted(times)[-1] if times else ""
        if not observed_at:
            continue
        try:
            record["date"] = datetime.strptime(
                observed_at[:10], "%Y-%m-%d"
            ).strftime("%d/%m/%Y")
            record["observed_at"] = observed_at
        except ValueError:
            continue

        if not (
            validate_temperature(record["temperature"])
            and validate_humidity(record["humidity"])
            and validate_wind(record["wind"])
            and validate_rain(record["rain"])
        ):
            continue
        records.append(record)
    return records


def ingest_current_weather(
    json_path: str | Path = JSON_PATH,
    client: ApiClient | None = None,
    config_path: str | Path = PROJECT_CONFIG_PATH,
) -> dict[str, Any]:
    """Fetch, normalize and persist current weather for configured zones."""
    logger = logging.getLogger("climegreen")
    try:
        project_config = load_project_config(config_path)
        source = str(project_config["ingestion"]["source"]).strip() or "open-meteo"
        territories = get_configured_territories()
        rows = fetch_current_forecasts(client, territories=territories)
        records = normalize_ingestion_rows(rows, source=source)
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
            if (record.get("source") or "manual") == "open-meteo"
        ]
        logger.warning(
            "Ingesta automática fallida; se utiliza caché local: %s",
            error,
        )
        return {
            "source": "open-meteo",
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
        existing = any(
            item.get("date") == record["date"]
            and item.get("zone") == record["zone"]
            and (item.get("source") or "manual") == source
            for item in data
        )
        if upsert_record(data, record):
            updated += 1 if existing else 0
            inserted += 1 if not existing else 0
    save_data(json_path, data)
    return {
        "source": source,
        "inserted": inserted,
        "updated": updated,
        "unchanged": len(records) - inserted - updated,
        "records": records,
        "status": "updated",
        "error": None,
    }
