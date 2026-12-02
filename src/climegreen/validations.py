"""Validation helpers for climate records."""

import math
from datetime import date, datetime
from typing import Any

TEMP_MIN, TEMP_MAX = -20.0, 50.0
HUMIDITY_MIN, HUMIDITY_MAX = 0.0, 100.0
WIND_MIN, WIND_MAX = 0.0, 150.0


def _is_in_range(value: Any, minimum: float, maximum: float) -> bool:
    """Return whether value is a finite number within an inclusive range."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False
    return math.isfinite(number) and minimum <= number <= maximum


def validate_date(date_string: str) -> bool:
    """Validate DD/MM/YYYY format, calendar validity, and non-future dates."""
    if not isinstance(date_string, str) or len(date_string.strip()) != 10:
        return False
    try:
        parsed_date = datetime.strptime(date_string.strip(), "%d/%m/%Y").date()
    except ValueError:
        return False
    return parsed_date <= date.today()


def validate_temperature(temperature: object) -> bool:
    return _is_in_range(temperature, TEMP_MIN, TEMP_MAX)


def validate_humidity(humidity: object) -> bool:
    return _is_in_range(humidity, HUMIDITY_MIN, HUMIDITY_MAX)


def validate_wind(wind: object) -> bool:
    return _is_in_range(wind, WIND_MIN, WIND_MAX)


def validate_rain(rain: object) -> bool:
    return _is_in_range(rain, 0.0, math.inf)


def validate_zone(zone: str, valid_zones: list[str]) -> bool:
    """Return whether zone is present in the valid zones list."""
    if not isinstance(zone, str) or not zone.strip():
        return False
    normalized_zone = zone.strip().casefold()
    return normalized_zone in {item.casefold() for item in valid_zones}
