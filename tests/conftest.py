"""Pytest configuration for ClimeGreen."""

import logging


def pytest_configure() -> None:
    """Prevent tests from writing to the application's production log."""
    logger = logging.getLogger("climegreen")
    for handler in list(logger.handlers):
        if isinstance(handler, logging.FileHandler):
            logger.removeHandler(handler)
            handler.close()
    logger._climegreen_configured = True
