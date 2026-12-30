"""Climate alert evaluation for heat, wind, and rain."""

import logging
from typing import Any

logger = logging.getLogger(__name__)

DISPLAY_LEVELS = {"RED": "ROJA", "YELLOW": "AMARILLA", "ORANGE": "NARANJA"}
DISPLAY_REASONS = {
    "EXTREME HEAT": "CALOR EXTREMO",
    "HEAT": "CALOR",
    "STRONG WIND": "VIENTO FUERTE",
    "WIND": "VIENTO",
    "TORRENTIAL RAIN": "LLUVIA TORRENCIAL",
    "INTENSE RAIN": "LLUVIA INTENSA",
}

RULES_BY_VARIABLE: dict[str, tuple[tuple[float, str, str, str], ...]] = {
    "temperature": (
        (40.0, "RED", "EXTREME HEAT", "°C"),
        (35.0, "YELLOW", "HEAT", "°C"),
    ),
    "wind": (
        (70.0, "RED", "STRONG WIND", "km/h"),
        (50.0, "ORANGE", "WIND", "km/h"),
    ),
    "rain": (
        (40.0, "RED", "TORRENTIAL RAIN", "mm"),
        (15.0, "YELLOW", "INTENSE RAIN", "mm"),
    ),
}


def evaluate_alerts(temperature: float, wind: float, rain: float) -> list[str]:
    """Return the highest active alert for each climate variable."""
    values = {"temperature": temperature, "wind": wind, "rain": rain}
    alerts: list[str] = []
    for variable, rules in RULES_BY_VARIABLE.items():
        value = values[variable]
        for threshold, level, reason, unit in rules:
            if value >= threshold:
                alerts.append(
                    f"ALERTA {DISPLAY_LEVELS[level]} POR {DISPLAY_REASONS[reason]} "
                    f"({value} {unit} >= {threshold:g} {unit})"
                )
                break
    return alerts


def evaluate_record(record: dict[str, Any]) -> list[str]:
    """Evaluate alerts from an English-keyed climate record."""
    return evaluate_alerts(
        temperature=float(record["temperature"]),
        wind=float(record["wind"]),
        rain=float(record["rain"]),
    )


def log_alerted_record(
    record: dict[str, Any],
    alerts: list[str],
    origin: str,
) -> None:
    """Log a persisted record when one or more alerts are active."""
    if not alerts:
        return
    logger.warning(
        "Registro generado con alertas",
        extra={
            "context": {
                "event": "record_with_alerts",
                "origin": origin,
                "source": record.get("source") or "manual",
                "date": record.get("date"),
                "zone": record.get("zone"),
                "temperature": record.get("temperature"),
                "humidity": record.get("humidity"),
                "wind": record.get("wind"),
                "rain": record.get("rain"),
                "alerts": alerts,
                "alert_count": len(alerts),
            }
        },
    )


def format_alert_block(alerts: list[str], zone: str | None = None) -> str:
    """Format alerts for display in the console or graphical interface."""
    if not alerts:
        return "Sin alertas meteorológicas activadas."
    header = f"Protocolos activados en {zone}:" if zone else "Protocolos activados:"
    return "\n".join([header, *[f"  - {alert}" for alert in alerts]])
