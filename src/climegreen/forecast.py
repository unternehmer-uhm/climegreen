"""Open-Meteo forecast retrieval for Spanish territories."""

from __future__ import annotations

import os
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any

from dotenv import load_dotenv

from .api_client import ApiClient, ApiError
from .config import VALID_ZONES
from .territories import SPANISH_TERRITORIES, Territory

MEASUREMENTS_START_DATE = "2026-12-20"
MEASUREMENTS_END_DATE = "2026-12-21"
ARCHIVE_API_URL = "https://archive-api.open-meteo.com/v1/archive"

WEATHER_DESCRIPTIONS = {
    0: "Despejado",
    1: "Mayormente despejado",
    2: "Parcialmente nuboso",
    3: "Nublado",
    45: "Niebla",
    48: "Niebla con escarcha",
    51: "Llovizna ligera",
    53: "Llovizna moderada",
    55: "Llovizna intensa",
    56: "Llovizna helada ligera",
    57: "Llovizna helada intensa",
    61: "Llueve ligeramente",
    63: "Llueve moderadamente",
    65: "Llueve intensamente",
    66: "Lluvia helada ligera",
    67: "Lluvia helada intensa",
    71: "Nevada ligera",
    73: "Nevada moderada",
    75: "Nevada intensa",
    77: "Granizos de nieve",
    80: "Chubascos ligeros",
    81: "Chubascos moderados",
    82: "Chubascos intensos",
    85: "Chubascos de nieve ligeros",
    86: "Chubascos de nieve intensos",
    95: "Tormenta",
    96: "Tormenta con granizo ligero",
    99: "Tormenta con granizo intenso",
}


def create_api_client() -> ApiClient:
    """Create an API client with public Open-Meteo defaults."""
    load_dotenv()
    return ApiClient(
        weather_base_url=(
            os.environ.get("OPEN_METEO_WEATHER_BASE_URL")
            or "https://api.open-meteo.com/v1"
        ),
        geocoding_base_url=(
            os.environ.get("OPEN_METEO_GEOCODING_BASE_URL")
            or "https://geocoding-api.open-meteo.com/v1"
        ),
    )


def _weather_description(weather_code: Any) -> str:
    try:
        return WEATHER_DESCRIPTIONS.get(int(weather_code), "Condición desconocida")
    except (TypeError, ValueError):
        return "Condición desconocida"


def _forecast_row(
    territory: Territory,
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    current = payload.get("current")
    units = payload.get("current_units")
    if not isinstance(current, dict) or not isinstance(units, dict):
        raise ApiError(
            f"Open-Meteo devolvió datos actuales inválidos para {territory.name}"
        )

    weather_code = current.get("weather_code")
    return {
        "territory": territory.name,
        "zone": territory.zone,
        "latitude": territory.latitude,
        "longitude": territory.longitude,
        "time": current.get("time", ""),
        "temperature": current.get("temperature_2m"),
        "temperature_unit": units.get("temperature_2m", "°C"),
        "apparent_temperature": current.get("apparent_temperature"),
        "apparent_temperature_unit": units.get("apparent_temperature", "°C"),
        "humidity": current.get("relative_humidity_2m"),
        "humidity_unit": units.get("relative_humidity_2m", "%"),
        "precipitation": current.get("precipitation"),
        "precipitation_unit": units.get("precipitation", "mm"),
        "rain": current.get("rain"),
        "rain_unit": units.get("rain", "mm"),
        "wind_speed": current.get("wind_speed_10m"),
        "wind_speed_unit": units.get("wind_speed_10m", "km/h"),
        "weather_code": weather_code,
        "condition": _weather_description(weather_code),
    }


def fetch_current_forecasts(
    client: ApiClient | None = None,
    *,
    territories: tuple[Territory, ...] | None = None,
) -> list[dict[str, Any]]:
    """Fetch current weather for all configured Spanish territories."""
    api_client = client or create_api_client()
    territory_list = (
        territories if territories is not None else SPANISH_TERRITORIES
    )
    response = api_client.get_weather(
        "forecast",
        {
            "latitude": ",".join(
                str(territory.latitude) for territory in territory_list
            ),
            "longitude": ",".join(
                str(territory.longitude) for territory in territory_list
            ),
            "current": (
                "temperature_2m,apparent_temperature,"
                "relative_humidity_2m,precipitation,rain,"
                "weather_code,wind_speed_10m"
            ),
            "timezone": "Europe/Madrid",
        },
    )
    if not isinstance(response, list):
        raise ApiError("La respuesta de previsión no es una lista")
    if len(response) != len(territory_list):
        raise ApiError(
            "Open-Meteo devolvió un número inesperado de territorios"
        )

    rows = []
    for territory, payload in zip(territory_list, response, strict=True):
        if not isinstance(payload, dict):
            raise ApiError(
                f"Open-Meteo devolvió datos inválidos para {territory.name}"
            )
        rows.append(_forecast_row(territory, payload))
    return rows


def fetch_measurement_records(
    client: ApiClient | None = None,
    *,
    territories: tuple[Territory, ...] | None = None,
) -> list[dict[str, Any]]:
    """Fetch and aggregate daily API data for the measurement page."""
    api_client = client or create_api_client()
    territory_list = (
        territories if territories is not None else SPANISH_TERRITORIES
    )
    response = api_client.get_weather(
        "forecast",
        {
            "latitude": ",".join(
                str(territory.latitude) for territory in territory_list
            ),
            "longitude": ",".join(
                str(territory.longitude) for territory in territory_list
            ),
            "start_date": MEASUREMENTS_START_DATE,
            "end_date": MEASUREMENTS_END_DATE,
            "daily": (
                "temperature_2m_mean,relative_humidity_2m_mean,"
                "wind_speed_10m_max,precipitation_sum"
            ),
            "timezone": "Europe/Madrid",
        },
    )
    if not isinstance(response, list):
        raise ApiError("La respuesta diaria no es una lista")
    if len(response) != len(territory_list):
        raise ApiError(
            "Open-Meteo devolvió un número inesperado de territorios"
        )

    values_by_date: dict[str, dict[str, dict[str, list[float]]]] = {}
    api_fields = {
        "temperature": "temperature_2m_mean",
        "humidity": "relative_humidity_2m_mean",
        "wind": "wind_speed_10m_max",
        "rain": "precipitation_sum",
    }
    for territory, payload in zip(territory_list, response, strict=True):
        if not isinstance(payload, dict) or not isinstance(
            payload.get("daily"), dict
        ):
            raise ApiError(
                f"Open-Meteo devolvió datos diarios inválidos para "
                f"{territory.name}"
            )
        daily = payload["daily"]
        dates = daily.get("time")
        if not isinstance(dates, list):
            raise ApiError(
                f"Open-Meteo no devolvió fechas para {territory.name}"
            )

        for index, date_value in enumerate(dates):
            date_text = str(date_value)
            zone_values = values_by_date.setdefault(date_text, {}).setdefault(
                territory.zone,
                {field: [] for field in api_fields},
            )
            for field, api_field in api_fields.items():
                field_values = daily.get(api_field)
                if not isinstance(field_values, list) or index >= len(field_values):
                    raise ApiError(
                        f"Open-Meteo no devolvió {api_field} para "
                        f"{territory.name}"
                    )
                value = field_values[index]
                if value is not None:
                    zone_values[field].append(float(value))

    records = []
    for date_text in sorted(values_by_date, reverse=True):
        date_label = datetime.strptime(date_text, "%Y-%m-%d").strftime(
            "%d/%m/%Y"
        )
        for zone in VALID_ZONES:
            zone_values = values_by_date[date_text].get(zone)
            if zone_values is None:
                continue
            record = {
                "date": date_label,
                "zone": zone,
            }
            for field, values in zone_values.items():
                if not values:
                    raise ApiError(
                        f"Open-Meteo no devolvió {field} para "
                        f"{zone} el {date_label}"
                    )
                record[field] = round(sum(values) / len(values), 2)
            records.append(record)
    return records


def historical_date_range(today: date | None = None) -> tuple[str, str]:
    """Return a two-year range ending the day before ``today``."""
    current_day = today or date.today()
    end_day = current_day - timedelta(days=1)
    try:
        start_day = current_day.replace(year=current_day.year - 2)
    except ValueError:
        start_day = current_day.replace(
            year=current_day.year - 2,
            month=3,
            day=1,
        ) - timedelta(days=1)
    return start_day.isoformat(), end_day.isoformat()


def fetch_historical_records(
    client: ApiClient | None = None,
    *,
    today: date | None = None,
    territories: tuple[Territory, ...] | None = None,
) -> list[dict[str, Any]]:
    """Fetch and aggregate two years of daily API data by zone."""
    api_client = client or create_api_client()
    territory_list = (
        territories if territories is not None else SPANISH_TERRITORIES
    )
    start_date, end_date = historical_date_range(today)
    response = api_client.get_weather(
        ARCHIVE_API_URL,
        {
            "latitude": ",".join(
                str(territory.latitude) for territory in territory_list
            ),
            "longitude": ",".join(
                str(territory.longitude) for territory in territory_list
            ),
            "start_date": start_date,
            "end_date": end_date,
            "daily": (
                "temperature_2m_mean,relative_humidity_2m_mean,"
                "wind_speed_10m_max,precipitation_sum"
            ),
            "timezone": "Europe/Madrid",
        },
    )
    if not isinstance(response, list):
        raise ApiError("La respuesta histórica no es una lista")
    if len(response) != len(territory_list):
        raise ApiError(
            "Open-Meteo devolvió un número inesperado de territorios"
        )

    values_by_date: dict[str, dict[str, dict[str, list[float]]]] = {}
    api_fields = {
        "temperature": "temperature_2m_mean",
        "humidity": "relative_humidity_2m_mean",
        "wind": "wind_speed_10m_max",
        "rain": "precipitation_sum",
    }
    for territory, payload in zip(territory_list, response, strict=True):
        if not isinstance(payload, dict) or not isinstance(
            payload.get("daily"), dict
        ):
            raise ApiError(
                f"Open-Meteo devolvió datos históricos inválidos para "
                f"{territory.name}"
            )
        daily = payload["daily"]
        dates = daily.get("time")
        if not isinstance(dates, list):
            raise ApiError(
                f"Open-Meteo no devolvió fechas históricas para "
                f"{territory.name}"
            )

        for index, date_value in enumerate(dates):
            date_text = str(date_value)
            zone_values = values_by_date.setdefault(date_text, {}).setdefault(
                territory.zone,
                {field: [] for field in api_fields},
            )
            for field, api_field in api_fields.items():
                field_values = daily.get(api_field)
                if not isinstance(field_values, list) or index >= len(field_values):
                    raise ApiError(
                        f"Open-Meteo no devolvió {api_field} para "
                        f"{territory.name}"
                    )
                value = field_values[index]
                if value is not None:
                    zone_values[field].append(float(value))

    records = []
    for date_text in sorted(values_by_date, reverse=True):
        date_label = datetime.strptime(date_text, "%Y-%m-%d").strftime(
            "%d/%m/%Y"
        )
        for zone in VALID_ZONES:
            zone_values = values_by_date[date_text].get(zone)
            if zone_values is None:
                continue
            record = {"date": date_label, "zone": zone}
            for field, values in zone_values.items():
                if not values:
                    raise ApiError(
                        f"Open-Meteo no devolvió {field} para "
                        f"{zone} el {date_label}"
                    )
                record[field] = round(sum(values) / len(values), 2)
            records.append(record)
    return records
