"""Central logging configuration for ClimeGreen."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

from .config import LOG_PATH

DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


class JsonFormatter(logging.Formatter):
    """Render structured logs with source and execution context."""

    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.fromtimestamp(record.created).strftime(DATE_FORMAT)
        context = getattr(record, "context", None)
        if isinstance(context, dict) and context.get("event") == "api_request":
            payload = context
        else:
            payload = {"message": record.getMessage()}
            if isinstance(context, dict):
                payload.update(context)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return (
            f"{timestamp} | {record.levelname} | {record.name} | "
            f"{json.dumps(payload, ensure_ascii=False)}"
        )


def configure_logging(log_path: str | Path = LOG_PATH) -> None:
    """Configure the shared ClimeGreen logger once.

    Args:
        log_path: File where log messages will be written.

    Returns:
        None. The shared ``climegreen`` logger is configured in place.
    """
    logger = logging.getLogger("climegreen")
    if getattr(logger, "_climegreen_configured", False):
        return

    path = Path(log_path)
    formatter = JsonFormatter()
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.setLevel(logging.INFO)
    logger.addHandler(console_handler)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except OSError as error:
        logger.warning(
            "No se pudo configurar el archivo de logs",
            extra={
                "context": {
                    "log_path": str(path),
                    "error": str(error),
                }
            },
        )
    logger.propagate = False
    logger._climegreen_configured = True
