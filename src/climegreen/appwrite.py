"""Appwrite Function entrypoint that serves the Flask interface from ``web.py``."""

from __future__ import annotations

import io
import logging
import sys
from typing import Any

from flask import Flask

from . import web
from .appwrite_storage import install, set_request_key
from .logging_config import configure_logging

logger = logging.getLogger(__name__)

# In Appwrite the JSON file is read-only, so records are kept in a table instead.
install(web)

app = web.app


def build_environ(req: Any) -> dict[str, Any]:
    """Translate an Appwrite function request into a WSGI environment."""
    body = req.body_binary or b""
    headers = {str(name).lower(): str(value) for name, value in dict(req.headers or {}).items()}
    scheme = req.scheme or "https"
    environ: dict[str, Any] = {
        "REQUEST_METHOD": req.method,
        "PATH_INFO": "/" + str(req.path or "").lstrip("/"),
        "QUERY_STRING": req.query_string or "",
        "SCRIPT_NAME": "",
        "SERVER_NAME": req.host or "",
        "SERVER_PORT": str(req.port or (443 if scheme == "https" else 80)),
        "SERVER_PROTOCOL": "HTTP/1.1",
        "wsgi.version": (1, 0),
        "wsgi.url_scheme": scheme,
        "wsgi.input": io.BytesIO(body),
        "wsgi.errors": sys.stderr,
        "wsgi.multithread": False,
        "wsgi.multiprocess": False,
        "wsgi.run_once": False,
        "CONTENT_LENGTH": str(len(body)),
    }
    for name, value in headers.items():
        key = name.upper().replace("-", "_")
        if key not in ("CONTENT_TYPE", "CONTENT_LENGTH"):
            key = "HTTP_" + key
        environ[key] = value
    environ.setdefault("HTTP_HOST", req.host or "")
    return environ


def handle(application: Flask, req: Any) -> tuple[int, dict[str, str], bytes]:
    """Run the WSGI app and return its status code, headers and body."""
    captured: dict[str, Any] = {}

    def start_response(status: str, headers: list[tuple[str, str]], exc_info: Any = None) -> Any:
        captured["status"] = status
        captured["headers"] = headers
        return lambda chunk: None

    body = application.wsgi_app(build_environ(req), start_response)
    try:
        payload = b"".join(chunk for chunk in body if isinstance(chunk, bytes))
    finally:
        if hasattr(body, "close"):
            body.close()

    status_code = int(captured["status"].split()[0])
    response_headers = {str(name): str(value) for name, value in captured["headers"]}
    return status_code, response_headers, payload


try:
    from aiohttp.web import Response as NativeResponse
except ImportError:  # Outside the Appwrite runtime aiohttp is not installed
    NativeResponse = None


def to_response(context: Any, status: int, headers: dict[str, str], body: bytes):
    """Build the function response, keeping the status and headers of the Flask reply."""
    if NativeResponse is None:
        return context.res.binary(body, status, headers)
    response_headers = {name: value for name, value in headers.items() if name.lower() != "content-length"}
    return NativeResponse(body=body, status=status, headers=response_headers)


def main(context: Any):
    """Entry point executed by the Appwrite Function runtime."""
    configure_logging()
    headers = dict(context.req.headers or {})
    set_request_key(headers.get("x-appwrite-key"))
    status, response_headers, body = handle(app, context.req)
    logger.info(
        "Solicitud Appwrite completada",
        extra={
            "context": {
                "method": context.req.method,
                "path": context.req.path,
                "status": status,
                "response_bytes": len(body),
            }
        },
    )
    context.log(f"{context.req.method} {context.req.path} -> {status} ({len(body)} bytes)")
    return to_response(context, status, response_headers, body)
