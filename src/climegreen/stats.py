"""Calculate climate measurement averages for daily, weekly, monthly, and yearly periods."""

import logging
from datetime import date, datetime
from typing import Any

from .config import VALID_ZONES
from .validations import (
    validate_date,
    validate_humidity,
    validate_rain,
    validate_temperature,
    validate_wind,
    validate_zone,
)

PERIODS = ("daily", "weekly", "monthly", "yearly")
MEASUREMENT_VALIDATORS = {
    "temperature": validate_temperature,
    "humidity": validate_humidity,
    "wind": validate_wind,
    "rain": validate_rain,
}
DATE_FORMATS = ("%d/%m/%Y", "%Y-%m-%d")
logger = logging.getLogger(__name__)


def _parse_date(value: Any) -> date | None:
    """Parse a supported date format and apply the application's date validation."""
    if not isinstance(value, str):
        return None

    for date_format in DATE_FORMATS:
        try:
            parsed = datetime.strptime(value.strip(), date_format).date()
        except ValueError:
            continue
        if validate_date(parsed.strftime("%d/%m/%Y")):
            return parsed
        return None
    return None


def _period_key(day: date, period: str) -> str:
    """Return the sortable label for the period containing a date."""
    if period == "daily":
        return day.strftime("%Y-%m-%d")
    if period == "weekly":
        year, week, _ = day.isocalendar()
        return f"{year}-W{week:02d}"
    if period == "monthly":
        return day.strftime("%Y-%m")
    if period == "yearly":
        return day.strftime("%Y")
    raise ValueError(f"Invalid period: {period!r}. Choose one of {PERIODS}.")


def _validated_measurements(record: dict[str, Any]) -> dict[str, float] | None:
    """Return numeric measurements for a complete, valid climate record."""
    zone = record.get("zone")
    if not validate_zone(zone, VALID_ZONES):
        return None

    measurements: dict[str, float] = {}
    for name, validator in MEASUREMENT_VALIDATORS.items():
        value = record.get(name)
        if not validator(value):
            return None
        measurements[name] = float(value)
    return measurements


def calculate_averages(
    records: list[dict[str, Any]],
    period: str,
    zone: str | None = None,
) -> dict[str, dict[str, float | int]]:
    """Calculate average measurements grouped by period.

    Records use the English keys ``date``, ``zone``, ``temperature``, ``humidity``,
    ``wind``, and ``rain``. Dates may use DD/MM/YYYY or YYYY-MM-DD. Records with
    invalid dates, zones, or measurements are excluded.

    When ``zone`` is provided, only matching zones are included, case-insensitively.
    Each result includes the average of all four measurements and the number of
    valid records in that period. Measurement averages are rounded to two decimals.
    """
    if period not in PERIODS:
        raise ValueError(f"Invalid period: {period!r}. Choose one of {PERIODS}.")

    normalized_zone = zone.strip().casefold() if zone is not None else None
    totals: dict[str, dict[str, float]] = {}
    counts: dict[str, int] = {}

    for record in records:
        if not isinstance(record, dict):
            continue

        day = _parse_date(record.get("date"))
        if day is None:
            continue

        measurements = _validated_measurements(record)
        if measurements is None:
            continue

        record_zone = record["zone"].strip().casefold()
        if normalized_zone is not None and record_zone != normalized_zone:
            continue

        key = _period_key(day, period)
        period_totals = totals.setdefault(key, dict.fromkeys(MEASUREMENT_VALIDATORS, 0.0))
        for name, value in measurements.items():
            period_totals[name] += value
        counts[key] = counts.get(key, 0) + 1

    result: dict[str, dict[str, float | int]] = {}
    for key in sorted(totals):
        result[key] = {
            name: round(total / counts[key], 2)
            for name, total in totals[key].items()
        }
        result[key]["count"] = counts[key]
    logger.info(
        "Cálculo de promedios completado",
        extra={
            "context": {
                "period": period,
                "zone": zone or "Todas",
                "input_records": len(records),
                "valid_records": sum(counts.values()),
                "periods": len(result),
            }
        },
    )
    return result


def print_averages(averages: dict[str, dict[str, float | int]]) -> None:
    """Print period averages as a simple table."""
    if not averages:
        print("There is no data to calculate statistics.")
        return

    names = tuple(MEASUREMENT_VALIDATORS)
    print(f"{'Period':<10}" + "".join(f"{name:>13}" for name in names) + f"{'Records':>9}")
    for key, row in averages.items():
        values = "".join(f"{row[name]:>13.2f}" for name in names)
        print(f"{key:<10}{values}{row['count']:>9}")
