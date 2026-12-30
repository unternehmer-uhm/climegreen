"""Interactive command-line interface for ClimeGreen."""

from __future__ import annotations

from typing import Any

from .alerts import evaluate_record, format_alert_block, log_alerted_record
from .config import JSON_PATH, VALID_ZONES
from .ingestion import ingest_current_weather, ingest_historical_weather
from .logging_config import configure_logging
from .storage import add_record, filter_by_zone, load_data, save_data
from .validations import (
    validate_date,
    validate_humidity,
    validate_rain,
    validate_temperature,
    validate_wind,
    validate_zone,
)


def request_text(prompt: str) -> str:
    """Request a non-empty text value."""
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("Error: este campo no puede estar vacío.")


def request_number(prompt: str) -> float:
    """Request a decimal number, accepting comma or dot as separator."""
    while True:
        value = input(prompt).strip().replace(",", ".")
        try:
            return float(value)
        except ValueError:
            print("Error: introduce un valor numérico.")


def validate_record(record: dict[str, Any]) -> list[str]:
    """Return validation errors for a climate record."""
    errors: list[str] = []
    if not validate_date(record["date"]):
        errors.append("La fecha debe usar DD/MM/YYYY y no puede ser futura.")
    if not validate_zone(record["zone"], VALID_ZONES):
        errors.append(f"La zona debe ser una de estas: {', '.join(VALID_ZONES)}.")
    if not validate_temperature(record["temperature"]):
        errors.append("La temperatura debe estar entre -20 y 50 °C.")
    if not validate_humidity(record["humidity"]):
        errors.append("La humedad debe estar entre 0 y 100 %.")
    if not validate_wind(record["wind"]):
        errors.append("El viento debe estar entre 0 y 150 km/h.")
    if not validate_rain(record["rain"]):
        errors.append("La lluvia debe ser mayor o igual a 0 mm.")
    return errors


def register_record() -> None:
    """Collect, validate, and persist one climate record."""
    record = {
        "date": request_text("Fecha (DD/MM/YYYY): "),
        "zone": request_text("Zona: "),
        "temperature": request_number("Temperatura (°C): "),
        "humidity": request_number("Humedad (%): "),
        "wind": request_number("Viento (km/h): "),
        "rain": request_number("Lluvia (mm): "),
        "source": "manual",
    }
    errors = validate_record(record)
    if errors:
        print("\nRegistro no válido:")
        for error in errors:
            print(f"- {error}")
        return

    data = load_data(JSON_PATH)
    if not add_record(data, record):
        print("Ya existe un registro para esa fecha y zona.")
        return
    save_data(JSON_PATH, data)
    alerts = evaluate_record(record)
    log_alerted_record(record, alerts, "console")
    print("\nRegistro guardado correctamente.")
    print(format_alert_block(alerts, zone=record["zone"]))


def show_records() -> None:
    """Display records filtered by zone."""
    zone = input("Zona (deja vacío para consultar todas): ").strip()
    if zone and zone.casefold() not in {item.casefold() for item in VALID_ZONES}:
        print(f"Zona desconocida. Elige una de estas: {', '.join(VALID_ZONES)}.")
        return
    records = filter_by_zone(load_data(JSON_PATH), zone or None)
    if not records:
        print("No se encontraron registros.")
        return
    for record in records:
        alerts = evaluate_record(record)
        status = " | ".join(alerts) if alerts else "Normal"
        print(
            f"{record['date']} | {record['zone']} | "
            f"{record['temperature']} °C | {status}"
        )


def show_history() -> None:
    """Display every persisted record, grouped in chronological order."""
    records = load_data(JSON_PATH)
    if not records:
        print("No hay registros históricos disponibles.")
        return
    for record in reversed(records):
        source = record.get("source") or "manual"
        print(
            f"{record.get('date', 'Fecha desconocida')} | "
            f"{record.get('zone', 'Zona desconocida')} | "
            f"{record.get('temperature', 'N/D')} °C | "
            f"{record.get('humidity', 'N/D')} % | "
            f"{record.get('wind', 'N/D')} km/h | "
            f"{record.get('rain', 'N/D')} mm | {source}"
        )


def ingest_external_weather() -> None:
    """Run instant automatic ingestion and report saved or cached records."""
    print("\nIniciando ingesta automática del momento actual...")
    result = ingest_current_weather()
    if result["status"] == "cache":
        print("No fue posible actualizar la API:")
        print(f"- {result['error']}")
        print("Se muestran los registros disponibles en caché.")
        for record in result["records"]:
            print(
                f"{record.get('date')} | {record.get('zone')} | "
                f"{record.get('temperature')} °C"
            )
        return
    print(
        f"Ingesta completada: {result['inserted']} insertados, "
        f"{result['updated']} actualizados, "
        f"{result['unchanged']} sin cambios."
    )
    for record in result["records"]:
        alerts = evaluate_record(record)
        status = " | ".join(alerts) if alerts else "Normal"
        print(
            f"{record['date']} | {record['zone']} | "
            f"{record['temperature']} °C | {status}"
        )


def ingest_historical_weather_external() -> None:
    """Run the explicit 90-day historical ingestion."""
    print("\nIniciando ingesta histórica de 90 días...")
    result = ingest_historical_weather()
    if result["status"] == "cache":
        print("No fue posible actualizar la API:")
        print(f"- {result['error']}")
        print("Se muestran los registros disponibles en caché.")
        return
    print(
        f"Ingesta histórica completada: {result['inserted']} insertados, "
        f"{result['updated']} actualizados, "
        f"{result['unchanged']} sin cambios."
    )


def run_console() -> None:
    """Run the interactive console menu."""
    configure_logging()
    while True:
        print("\n=== CLIMEGREEN ===")
        print("1) Registrar medición")
        print("2) Consultar por zona")
        print("3) Histórico")
        print("4) Ingesta automática (momento actual)")
        print("5) Ingesta histórica (90 días)")
        print("6) Salir")
        try:
            option = input("Selecciona una opción (1-6): ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nHasta pronto.")
            return
        if option == "1":
            register_record()
        elif option == "2":
            show_records()
        elif option == "3":
            show_history()
        elif option == "4":
            ingest_external_weather()
        elif option == "5":
            ingest_historical_weather_external()
        elif option == "6":
            print("Hasta pronto.")
            return
        else:
            print("Opción no válida.")
