"""Open-Meteo forecast retrieval for Spanish territories."""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from datetime import date, datetime, timedelta
from typing import Any

from dotenv import load_dotenv

from .api_client import ApiClient, ApiError
from .territories import SPANISH_TERRITORIES, Territory

logger = logging.getLogger(__name__)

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
        logger.warning(
            "Código meteorológico desconocido",
            extra={"context": {"weather_code": weather_code}},
        )
        return "Condición desconocida"


def _format_observed_time(value: Any) -> str:
    """Format an ISO Open-Meteo timestamp for display."""
    text = str(value).strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        parsed = parsed.replace(tzinfo=None)
        return parsed.strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return text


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
    observed_at = str(current.get("time", "")).strip()
    return {
        "territory": territory.name,
        "zone": territory.zone,
        "latitude": territory.latitude,
        "longitude": territory.longitude,
        "time": observed_at,
        "display_time": _format_observed_time(observed_at),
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
    logger.info(
        "Previsión actual recibida",
        extra={
            "context": {
                "territories": len(territory_list),
                "responses": len(response),
            }
        },
    )

    rows = []
    for territory, payload in zip(territory_list, response, strict=True):
        if not isinstance(payload, dict):
            raise ApiError(
                f"Open-Meteo devolvió datos inválidos para {territory.name}"
            )
        rows.append(_forecast_row(territory, payload))
    return rows


def measurement_date_range(today: date | None = None) -> tuple[str, str]:
    """Return the two-day range ending yesterday."""
    current_day = today or date.today()
    return (
        (current_day - timedelta(days=2)).isoformat(),
        (current_day - timedelta(days=1)).isoformat(),
    )


def fetch_measurement_records(
    client: ApiClient | None = None,
    *,
    territories: tuple[Territory, ...] | None = None,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """Fetch and aggregate daily API data for the measurement page."""
    api_client = client or create_api_client()
    territory_list = (
        territories if territories is not None else SPANISH_TERRITORIES
    )
    start_date, end_date = measurement_date_range(today)
    response = api_client.get_weather(
        "forecast",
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
        raise ApiError("La respuesta diaria no es una lista")
    if len(response) != len(territory_list):
        raise ApiError(
            "Open-Meteo devolvió un número inesperado de territorios"
        )
    logger.info(
        "Mediciones diarias recibidas",
        extra={
            "context": {
                "territories": len(territory_list),
                "responses": len(response),
                "start_date": start_date,
                "end_date": end_date,
            }
        },
    )

    api_fields = {
        "temperature": "temperature_2m_mean",
        "humidity": "relative_humidity_2m_mean",
        "wind": "wind_speed_10m_max",
        "rain": "precipitation_sum",
    }
    records = []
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
            record = {
                "date": datetime.strptime(
                    date_text, "%Y-%m-%d"
                ).strftime("%d/%m/%Y"),
                "zone": territory.zone,
                "region": territory.name,
                "source": "open-meteo",
            }
            for field, api_field in api_fields.items():
                field_values = daily.get(api_field)
                if not isinstance(field_values, list) or index >= len(field_values):
                    raise ApiError(
                        f"Open-Meteo no devolvió {api_field} para "
                        f"{territory.name}"
                    )
                value = field_values[index]
                if value is None:
                    raise ApiError(
                        f"Open-Meteo no devolvió {api_field} para "
                        f"{territory.name}"
                    )
                record[field] = float(value)
            records.append(record)
    records.sort(
        key=lambda record: (
            -datetime.strptime(record["date"], "%d/%m/%Y").toordinal(),
            record["region"],
        )
    )
    return records


def historical_date_range(today: date | None = None) -> tuple[str, str]:
    """Return a 90-day range ending the day before ``today``."""
    current_day = today or date.today()
    end_day = current_day - timedelta(days=1)
    start_day = end_day - timedelta(days=89)
    return start_day.isoformat(), end_day.isoformat()


def fetch_historical_records(
    client: ApiClient | None = None,
    *,
    today: date | None = None,
    territories: tuple[Territory, ...] | None = None,
) -> list[dict[str, Any]]:
    """Fetch 90 days of daily API data for configured territories."""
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
    logger.info(
        "Datos históricos recibidos",
        extra={
            "context": {
                "territories": len(territory_list),
                "responses": len(response),
                "start_date": start_date,
                "end_date": end_date,
            }
        },
    )

    api_fields = {
        "temperature": "temperature_2m_mean",
        "humidity": "relative_humidity_2m_mean",
        "wind": "wind_speed_10m_max",
        "rain": "precipitation_sum",
    }
    records = []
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
            record = {
                "date": datetime.strptime(
                    date_text, "%Y-%m-%d"
                ).strftime("%d/%m/%Y"),
                "zone": territory.zone,
                "region": territory.name,
                "source": "open-meteo",
            }
            for field, api_field in api_fields.items():
                field_values = daily.get(api_field)
                if not isinstance(field_values, list) or index >= len(field_values):
                    raise ApiError(
                        f"Open-Meteo no devolvió {api_field} para "
                        f"{territory.name}"
                    )
                value = field_values[index]
                if value is None:
                    raise ApiError(
                        f"Open-Meteo no devolvió {api_field} para "
                        f"{territory.name}"
                    )
                record[field] = float(value)
            records.append(record)
    records.sort(
        key=lambda record: (
            -datetime.strptime(record["date"], "%d/%m/%Y").toordinal(),
            record["region"],
        )
    )
    return records
