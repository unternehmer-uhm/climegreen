"""HTTP client for Open-Meteo weather and geocoding APIs."""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Mapping
from typing import Any

import requests
from dotenv import load_dotenv

from .logging_config import configure_logging

logger = logging.getLogger(__name__)


class ApiConfigurationError(RuntimeError):
    """Raised when required Open-Meteo configuration is unavailable."""


class ApiError(RuntimeError):
    """Raised when Open-Meteo returns an invalid or unsuccessful response."""


class ApiClient:
    """Request weather and geocoding data from Open-Meteo."""

    def __init__(
        self,
        weather_base_url: str | None = None,
        geocoding_base_url: str | None = None,
        timeout: float = 30.0,
        user_agent: str | None = None,
        max_retries: int = 3,
        retry_delay: float = 1.0,
        api_key: str | None = None,
        session: requests.Session | None = None,
    ) -> None:
        """Create a configured Open-Meteo API client.

        Args:
            weather_base_url: Weather API root. If omitted, reads
                ``OPEN_METEO_WEATHER_BASE_URL``.
            geocoding_base_url: Geocoding API root. If omitted, reads
                ``OPEN_METEO_GEOCODING_BASE_URL``.
            timeout: Timeout in seconds for each HTTP request.
            user_agent: User-Agent sent with each HTTP request. If omitted,
                reads ``OPEN_METEO_USER_AGENT``.
            max_retries: Number of retries after the first request.
            retry_delay: Seconds to wait between retries.
            api_key: Optional Open-Meteo API key. If omitted, reads
                ``OPEN_METEO_API_KEY``.
            session: Optional requests session for tests or custom transport.

        Returns:
            None. The client stores the configuration for later requests.

        Raises:
            ApiConfigurationError: If either base URL is not configured.
        """
        load_dotenv()
        self.weather_base_url = (
            weather_base_url
            or os.environ.get("OPEN_METEO_WEATHER_BASE_URL")
            or ""
        ).strip().rstrip("/")
        self.geocoding_base_url = (
            geocoding_base_url
            or os.environ.get("OPEN_METEO_GEOCODING_BASE_URL")
            or ""
        ).strip().rstrip("/")
        self.timeout = timeout
        self.user_agent = (
            user_agent
            or os.environ.get("OPEN_METEO_USER_AGENT")
            or "ClimeGreen/1.0"
        ).strip() or "ClimeGreen/1.0"
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.api_key = (
            api_key or os.environ.get("OPEN_METEO_API_KEY") or ""
        ).strip()
        self.session = session or requests.Session()

        if not self.weather_base_url:
            logger.error("OPEN_METEO_WEATHER_BASE_URL no está configurada")
            raise ApiConfigurationError(
                "OPEN_METEO_WEATHER_BASE_URL no está configurada"
            )
        if not self.geocoding_base_url:
            logger.error("OPEN_METEO_GEOCODING_BASE_URL no está configurada")
            raise ApiConfigurationError(
                "OPEN_METEO_GEOCODING_BASE_URL no está configurada"
            )
        if self.timeout <= 0:
            raise ApiConfigurationError("timeout debe ser mayor que cero")
        if self.max_retries < 0:
            raise ApiConfigurationError("max_retries no puede ser negativo")
        if self.retry_delay < 0:
            raise ApiConfigurationError("retry_delay no puede ser negativo")

        logger.info(
            "Cliente Open-Meteo configurado",
            extra={
                "context": {
                    "weather_base_url": self.weather_base_url,
                    "geocoding_base_url": self.geocoding_base_url,
                    "timeout_seconds": self.timeout,
                    "max_retries": self.max_retries,
                }
            },
        )

    @staticmethod
    def _build_url(base_url: str, endpoint: str) -> str:
        """Build a complete URL from an API root and endpoint.

        Args:
            base_url: Configured API root.
            endpoint: Absolute URL or endpoint relative to ``base_url``.

        Returns:
            A complete URL ready for an HTTP request.
        """
        if endpoint.startswith(("http://", "https://")):
            return endpoint
        if not endpoint:
            return base_url
        return f"{base_url}/{endpoint.lstrip('/')}"

    @staticmethod
    def _log_request(
        operation: str,
        status: int,
        latency_ms: float,
        success: bool,
        attempt: int,
        error: str | None = None,
    ) -> None:
        """Write one structured API request log entry."""
        context = {
            "event": "api_request",
            "operation": operation,
            "status": status,
            "latency_ms": round(latency_ms, 2),
            "success": success,
            "attempt": attempt,
        }
        if error:
            context["error"] = error
        level = logging.INFO if success else (
            logging.WARNING
            if status and status < 500
            else logging.ERROR
        )
        logger.log(
            level,
            "Solicitud HTTP %s",
            operation,
            extra={"context": context},
        )

    def _request_json(
        self,
        url: str,
        operation: str,
        params: Mapping[str, Any] | None = None,
    ) -> Any:
        """Perform an HTTP request and decode its JSON response.

        Args:
            url: Complete URL to request.
            operation: Label used in logs for the request.
            params: Query parameters sent with the request.

        Returns:
            The decoded JSON value.

        Raises:
            ApiError: If the request fails, returns HTTP errors, or contains
                invalid JSON.
        """
        request_params = dict(params or {})
        if self.api_key:
            request_params["apikey"] = self.api_key

        for attempt in range(self.max_retries + 1):
            started = time.perf_counter()
            status = 0
            try:
                response = self.session.get(
                    url,
                    params=request_params,
                    headers={"User-Agent": self.user_agent},
                    timeout=self.timeout,
                )
                status = response.status_code
                latency_ms = (time.perf_counter() - started) * 1000
                response.raise_for_status()
            except requests.Timeout as error:
                latency_ms = (time.perf_counter() - started) * 1000
                self._log_request(
                    operation,
                    status,
                    latency_ms,
                    False,
                    attempt + 1,
                    "timeout",
                )
                if attempt < self.max_retries:
                    time.sleep(self.retry_delay)
                    continue
                raise ApiError(
                    "Timeout en la solicitud Open-Meteo"
                ) from error
            except requests.HTTPError as error:
                latency_ms = (time.perf_counter() - started) * 1000
                if status == 429:
                    reason = "Límite diario de Open-Meteo alcanzado"
                    try:
                        payload = response.json()
                    except ValueError:
                        payload = {}
                    if isinstance(payload, dict) and payload.get("reason"):
                        reason = str(payload["reason"])
                    retry_after = getattr(response, "headers", {}).get(
                        "Retry-After"
                    )
                    if retry_after:
                        reason = f"{reason}; reintentar después de {retry_after}s"
                    self._log_request(
                        operation,
                        status,
                        latency_ms,
                        False,
                        attempt + 1,
                        reason,
                    )
                    raise ApiError(reason) from error
                retryable = status == 429 or status >= 500
                self._log_request(
                    operation,
                    status,
                    latency_ms,
                    False,
                    attempt + 1,
                    str(error),
                )
                if retryable and attempt < self.max_retries:
                    time.sleep(self.retry_delay)
                    continue
                raise ApiError(
                    f"Error HTTP Open-Meteo: {status}"
                ) from error
            except requests.RequestException as error:
                latency_ms = (time.perf_counter() - started) * 1000
                self._log_request(
                    operation,
                    status,
                    latency_ms,
                    False,
                    attempt + 1,
                    str(error),
                )
                if attempt < self.max_retries:
                    time.sleep(self.retry_delay)
                    continue
                raise ApiError(
                    "Error de red en la solicitud Open-Meteo"
                ) from error

            try:
                data = response.json()
            except ValueError as error:
                self._log_request(
                    operation,
                    status,
                    latency_ms,
                    False,
                    attempt + 1,
                    "invalid_json",
                )
                raise ApiError(
                    "La respuesta Open-Meteo no contiene JSON válido"
                ) from error

            if isinstance(data, dict) and data.get("error") is True:
                reason = data.get("reason", "respuesta de error")
                self._log_request(
                    operation,
                    status,
                    latency_ms,
                    False,
                    attempt + 1,
                    str(reason),
                )
                raise ApiError(
                    f"Open-Meteo rechazó la solicitud: {reason}"
                )
            self._log_request(
                operation,
                status,
                latency_ms,
                True,
                attempt + 1,
            )
            return data

        raise ApiError("Se agotaron los reintentos de Open-Meteo")

    def get_weather(
        self,
        endpoint: str = "forecast",
        params: Mapping[str, Any] | None = None,
    ) -> Any:
        """Request a weather endpoint and decode its JSON response.

        Args:
            endpoint: Weather endpoint or absolute URL.
            params: Query parameters such as latitude, longitude and variables.

        Returns:
            The decoded weather JSON response.

        Raises:
            ApiError: If the request fails or the response is invalid.
        """
        url = self._build_url(self.weather_base_url, endpoint)
        return self._request_json(url, "weather", params)

    def geocode(
        self,
        location_name: str,
        count: int = 1,
        language: str = "es",
    ) -> dict[str, Any]:
        """Resolve a location name through the Open-Meteo geocoding API.

        Args:
            location_name: City, town or place name to search.
            count: Maximum number of candidates requested from the API.
            language: Language used for returned location names.

        Returns:
            The first geocoding result containing its coordinates.

        Raises:
            ApiError: If the name is empty, the response is invalid, or no
                location is found.
        """
        name = location_name.strip()
        if not name:
            raise ApiError("El nombre de la ubicación no puede estar vacío")

        url = self._build_url(self.geocoding_base_url, "search")
        data = self._request_json(
            url,
            "geocoding",
            {
                "name": name,
                "count": count,
                "language": language,
                "format": "json",
            },
        )
        if not isinstance(data, dict):
            raise ApiError(
                "La respuesta de geocodificación no es un objeto JSON"
            )

        results = data.get("results")
        if not isinstance(results, list) or not results:
            raise ApiError(
                f"No se encontraron ubicaciones para '{location_name}'"
            )

        location = results[0]
        if not isinstance(location, dict):
            raise ApiError(
                "El resultado de geocodificación no es un objeto JSON"
            )
        return location

    def get_weather_for_location(
        self,
        location_name: str,
        weather_params: Mapping[str, Any] | None = None,
        *,
        count: int = 1,
        language: str = "es",
    ) -> dict[str, Any]:
        """Geocode a location and request its weather forecast.

        Args:
            location_name: City, town or place name to geocode.
            weather_params: Additional weather query parameters. Latitude and
                longitude are always replaced with the geocoding result.
            count: Maximum number of geocoding candidates requested.
            language: Language used for the geocoding response.

        Returns:
            A dictionary with ``location`` and ``weather`` keys.

        Raises:
            ApiError: If geocoding or weather requests fail, or either response
                has an invalid shape.
        """
        location = self.geocode(location_name, count=count, language=language)
        latitude = location.get("latitude")
        longitude = location.get("longitude")
        if latitude is None or longitude is None:
            raise ApiError(
                "El resultado de geocodificación no contiene coordenadas"
            )

        params = dict(weather_params or {})
        params["latitude"] = latitude
        params["longitude"] = longitude
        weather = self.get_weather("forecast", params)
        if not isinstance(weather, dict):
            raise ApiError(
                "La respuesta meteorológica no es un objeto JSON"
            )

        return {
            "location": location,
            "weather": weather,
        }