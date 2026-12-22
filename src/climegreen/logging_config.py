"""Central logging configuration for ClimeGreen."""

from __future__ import annotations

import logging
from pathlib import Path

from .config import LOG_PATH

LOG_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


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
    path.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT)
    file_handler = logging.FileHandler(path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.setLevel(logging.INFO)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.propagate = False
    logger._climegreen_configured = True
