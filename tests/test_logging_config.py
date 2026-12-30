import json
import logging
import re

from climegreen.logging_config import JsonFormatter


def test_api_request_log_uses_requested_prefix_and_json_payload():
    context = {
        "event": "api_request",
        "operation": "weather",
        "status": 200,
        "latency_ms": 2828.64,
        "success": True,
        "attempt": 1,
    }
    record = logging.LogRecord(
        "climegreen.api_client",
        logging.INFO,
        __file__,
        1,
        "Solicitud HTTP %s",
        ("weather",),
        None,
    )
    record.context = context

    formatted = JsonFormatter().format(record)
    timestamp, level, logger, payload = formatted.split(" | ", 3)

    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", timestamp)
    assert level == "INFO"
    assert logger == "climegreen.api_client"
    assert json.loads(payload) == context
