"""HTTP client for the AEMET OpenData API."""

from __future__ import annotations

import logging
import os
from typing import Any

import requests
from dotenv import load_dotenv

from .logging_config import configure_logging

logger = logging.getLogger(__name__)


class AemetConfigurationError(RuntimeError):
    """Raised when required AEMET configuration is not available."""


class AemetApiError(RuntimeError):
    """Raised when AEMET returns an invalid or unsuccessful response."""


class AemetClient:
    """Download JSON responses from AEMET's two-step OpenData API."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        """Create a configured AEMET client.

        Args:
            api_key: AEMET API key. If omitted, reads ``AEMET_API_KEY``.
            base_url: AEMET base URL. If omitted, reads ``AEMET_BASE_URL``.
            timeout: Timeout in seconds for each HTTP request.
            session: Optional requests session for tests or custom transport.

        Returns:
            None. The client stores the configuration for later requests.
        """
        load_dotenv()
        self.api_key = (api_key or os.environ.get("AEMET_API_KEY") or "").strip()
        self.base_url = (
            base_url or os.environ.get("AEMET_BASE_URL") or ""
        ).strip().rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()

        if not self.api_key:
            logger.error("AEMET_API_KEY no está configurada")
            raise AemetConfigurationError("AEMET_API_KEY no está configurada")

        if not self.base_url:
            logger.error("AEMET_BASE_URL no está configurada")
            raise AemetConfigurationError("AEMET_BASE_URL no está configurada")

        logger.info("Cliente AEMET configurado")

    def _build_url(self, endpoint: str) -> str:
        """Build a complete AEMET URL from an endpoint.

        Args:
            endpoint: Absolute URL or endpoint relative to the base URL.

        Returns:
            A complete URL ready for an HTTP request.
        """
        if endpoint.startswith(("http://", "https://")):
            return endpoint
        return f"{self.base_url}/{endpoint.lstrip('/')}"

    def _request_json(self, url: str, operation: str) -> Any:
        """Perform one HTTP request and decode its JSON response.

        Args:
            url: Complete URL to request.
            operation: Label used in logs to identify this request.

        Returns:
            The decoded JSON value.

        Raises:
            AemetApiError: If the request times out, fails, or returns invalid JSON.
        """
        logger.info("Solicitud AEMET iniciada: operación=%s", operation)
        try:
            response = self.session.get(
                url,
                headers={"api_key": self.api_key},
                timeout=self.timeout,
            )
        except requests.Timeout as error:
            logger.exception("Timeout en solicitud AEMET: operación=%s", operation)
            raise AemetApiError("Timeout en la solicitud AEMET") from error
        except requests.RequestException as error:
            logger.exception("Error de red AEMET: operación=%s", operation)
            raise AemetApiError("Error de red en la solicitud AEMET") from error

        logger.info(
            "Respuesta AEMET recibida: operación=%s, status=%d",
            operation,
            response.status_code,
        )
        try:
            response.raise_for_status()
        except requests.HTTPError as error:
            logger.warning(
                "Error HTTP AEMET: operación=%s, status=%d",
                operation,
                response.status_code,
            )
            raise AemetApiError(
                f"Error HTTP AEMET: {response.status_code}"
            ) from error

        try:
            return response.json()
        except ValueError as error:
            logger.exception("Respuesta AEMET no contiene JSON válido")
            raise AemetApiError("La respuesta AEMET no contiene JSON válido") from error

    def get_json(self, endpoint: str) -> Any:
        """Request an endpoint and follow AEMET's temporary data URL.

        Args:
            endpoint: AEMET endpoint or absolute URL to request.

        Returns:
            Decoded JSON returned by the temporary data URL.

        Raises:
            AemetApiError: If AEMET rejects the request or the response is invalid.
        """
        url = self._build_url(endpoint)
        initial = self._request_json(url, "endpoint")
        if not isinstance(initial, dict):
            logger.warning("Respuesta inicial AEMET no es un objeto JSON")
            raise AemetApiError("La respuesta inicial AEMET no es un objeto JSON")

        status = initial.get("estado")
        if status != 200:
            logger.warning(
                "AEMET rechazó la solicitud: estado=%s, descripción=%s",
                status,
                initial.get("descripcion", ""),
            )
            raise AemetApiError(
                f"AEMET rechazó la solicitud: estado={status}"
            )

        data_url = initial.get("datos")
        if not isinstance(data_url, str) or not data_url:
            logger.info("Respuesta AEMET sin URL de datos")
            return initial

        logger.info("AEMET devolvió una URL temporal de datos")
        data = self._request_json(data_url, "datos")
        if isinstance(data, (list, dict)):
            logger.info("Datos AEMET descargados: elementos=%d", len(data))
        else:
            logger.info("Datos AEMET descargados")
        return data

    def test_connection(self, endpoint: str = "/maestro/municipios") -> Any:
        """Run a simple AEMET request for connection testing.

        Args:
            endpoint: AEMET endpoint to request.

        Returns:
            Decoded JSON returned by AEMET.

        Raises:
            AemetApiError: If the connection or response validation fails.
        """
        logger.info("Prueba de conexión AEMET iniciada")
        data = self.get_json(endpoint)
        logger.info("Prueba de conexión AEMET completada")
        return data


def main() -> None:
    """Configure logging and run a standalone AEMET connection test.

    Args:
        None.

    Returns:
        None. The test result is recorded in the ClimeGreen log.

    Raises:
        AemetConfigurationError: If ``AEMET_API_KEY`` is not configured.
        AemetApiError: If the AEMET request fails.
    """
    configure_logging()
    data = AemetClient().test_connection()
    element_count = len(data) if isinstance(data, (list, dict)) else 0
    logger.info(
        "Prueba AEMET finalizada: elementos=%d",
        element_count,
    )


if __name__ == "__main__":
    main()