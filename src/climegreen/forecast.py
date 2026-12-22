"""Open-Meteo forecast retrieval for Spanish territories."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

from dotenv import load_dotenv

from .api_client import ApiClient, ApiError
from .territories import SPANISH_TERRITORIES, Territory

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


def fetch_current_forecasts(client: ApiClient | None = None) -> list[dict[str, Any]]:
    """Fetch current weather for all configured Spanish territories."""
    api_client = client or create_api_client()
    response = api_client.get_weather(
        "forecast",
        {
            "latitude": ",".join(
                str(territory.latitude) for territory in SPANISH_TERRITORIES
            ),
            "longitude": ",".join(
                str(territory.longitude) for territory in SPANISH_TERRITORIES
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
    if len(response) != len(SPANISH_TERRITORIES):
        raise ApiError(
            "Open-Meteo devolvió un número inesperado de territorios"
        )

    rows = []
    for territory, payload in zip(SPANISH_TERRITORIES, response, strict=True):
        if not isinstance(payload, dict):
            raise ApiError(
                f"Open-Meteo devolvió datos inválidos para {territory.name}"
            )
        rows.append(_forecast_row(territory, payload))
    return rows
