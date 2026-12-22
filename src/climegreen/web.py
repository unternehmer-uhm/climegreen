"""Public Flask interface for ClimeGreen."""

from __future__ import annotations

import csv
import io
import logging
from datetime import datetime
from math import ceil
from pathlib import Path

from flask import Flask, Response, render_template, request

from .alerts import evaluate_record
from .api_client import ApiConfigurationError, ApiError
from .config import JSON_PATH, TERRITORY_CONFIG_PATH, VALID_ZONES
from .forecast import (
    fetch_current_forecasts,
    fetch_historical_records,
    fetch_measurement_records,
)
from .logging_config import configure_logging
from .stats import calculate_averages
from .storage import add_record, load_data, save_data
from .territories import (
    SPANISH_TERRITORIES,
    TERRITORY_NAMES,
    TerritoryConfigurationError,
    get_configured_territories,
    load_zone_assignments,
    save_zone_assignments,
)
from .validations import (
    validate_date,
    validate_humidity,
    validate_rain,
    validate_temperature,
    validate_wind,
    validate_zone,
)

PACKAGE_DIR = Path(__file__).resolve().parent
logger = logging.getLogger(__name__)


def create_app(
    json_path: str | Path = JSON_PATH,
    territory_config_path: str | Path = TERRITORY_CONFIG_PATH,
) -> Flask:
    configure_logging()
    logger.info("Aplicación Flask creada")
    app = Flask(
        __name__,
        template_folder=str(PACKAGE_DIR / "templates"),
        static_folder=str(PACKAGE_DIR / "static"),
    )
    app.config["JSON_PATH"] = Path(json_path)
    app.config["TERRITORY_CONFIG_PATH"] = Path(territory_config_path)

    def configured_territories():
        return get_configured_territories(app.config["TERRITORY_CONFIG_PATH"])

    def normalize_date(value: object) -> str:
        text = str(value).strip()
        for date_format in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(text, date_format).strftime("%d/%m/%Y")
            except ValueError:
                continue
        return text

    def alert_severity(record: dict) -> str:
        alerts = evaluate_record(record)
        alert_text = " | ".join(alerts).upper()
        if "ALERTA ROJA" in alert_text:
            return "red"
        if "ALERTA NARANJA" in alert_text:
            return "orange"
        if "ALERTA AMARILLA" in alert_text:
            return "yellow"
        return "normal"

    def normalized_records() -> list[dict]:
        records = load_data(app.config["JSON_PATH"])
        normalized = []
        for record in records:
            if not isinstance(record, dict):
                continue
            item = {
                "date": normalize_date(record.get("date", record.get("fecha", ""))),
                "zone": str(record.get("zone", record.get("zona", ""))),
                "temperature": record.get("temperature", record.get("temperatura", "")),
                "humidity": record.get("humidity", record.get("humedad", "")),
                "wind": record.get("wind", record.get("viento", "")),
                "rain": record.get("rain", record.get("lluvia", "")),
            }
            try:
                item["_date"] = datetime.strptime(item["date"], "%d/%m/%Y")
            except ValueError:
                item["_date"] = datetime.min
            normalized.append(item)
        return sorted(normalized, key=lambda item: item["_date"], reverse=True)

    def statistics_records() -> tuple[list[dict], str | None]:
        manual_records = normalized_records()
        try:
            api_records = fetch_historical_records(
                territories=configured_territories()
            )
            api_error_message = None
        except (ApiConfigurationError, ApiError, TerritoryConfigurationError) as error:
            logger.error("No se pudieron obtener estadísticas API: %s", error)
            api_records = []
            api_error_message = (
                "No se pudieron obtener los datos históricos de Open-Meteo. "
                "Se muestran los datos manuales disponibles."
            )

        records_by_key = {
            (record["date"], record["zone"]): record
            for record in manual_records
        }
        for record in api_records:
            records_by_key[(record["date"], record["zone"])] = record
        return list(records_by_key.values()), api_error_message

    @app.route("/", methods=["GET", "POST"])
    def index():
        message = None
        message_type = "success"
        if request.method == "POST":
            logger.info("Solicitud POST recibida en /")
            record = {
                "date": normalize_date(request.form.get("date", "")),
                "zone": request.form.get("zone", "").strip(),
                "temperature": request.form.get("temperature", ""),
                "humidity": request.form.get("humidity", ""),
                "wind": request.form.get("wind", ""),
                "rain": request.form.get("rain", ""),
                "source": "manual",
            }
            try:
                record["temperature"] = float(str(record["temperature"]).replace(",", "."))
                record["humidity"] = float(str(record["humidity"]).replace(",", "."))
                record["wind"] = float(str(record["wind"]).replace(",", "."))
                record["rain"] = float(str(record["rain"]).replace(",", "."))
            except ValueError:
                record = {}

            if not record:
                logger.warning("Formulario rechazado: campos numéricos inválidos")
                message = "Todos los campos numéricos deben contener números."
                message_type = "error"
            else:
                validations = (
                    (validate_date(record["date"]), "La fecha no es válida."),
                    (validate_zone(record["zone"], VALID_ZONES), "La zona no es válida."),
                    (validate_temperature(record["temperature"]), "La temperatura está fuera de rango."),
                    (validate_humidity(record["humidity"]), "La humedad está fuera de rango."),
                    (validate_wind(record["wind"]), "El viento está fuera de rango."),
                    (validate_rain(record["rain"]), "La lluvia no es válida."),
                )
                errors = [text for valid, text in validations if not valid]
                if errors:
                    logger.warning("Formulario rechazado: %s", " | ".join(errors))
                    message = " ".join(errors)
                    message_type = "error"
                else:
                    data = load_data(app.config["JSON_PATH"])
                    if add_record(data, record):
                        save_data(app.config["JSON_PATH"], data)
                        alerts = evaluate_record(record)
                        logger.info(
                            "Registro guardado: %s - %s",
                            record["zone"],
                            record["date"],
                        )
                        message = "Registro guardado correctamente." if not alerts else "Registro guardado con alertas activadas: " + " | ".join(alerts)
                        message_type = "warning" if alerts else "success"
                    else:
                        logger.warning(
                            "Registro duplicado rechazado: %s - %s",
                            record["zone"],
                            record["date"],
                        )
                        message = "Ya existe un registro para esa fecha y zona."
                        message_type = "error"

        zone_filter = request.args.get("zone", "Todas")
        date_filter = normalize_date(request.args.get("date", "")) if request.args.get("date") else ""
        alerts_only = request.args.get("alerts") == "1"

        manual_records = normalized_records()
        try:
            api_records = fetch_measurement_records(
                territories=configured_territories()
            )
            api_error_message = None
        except (ApiConfigurationError, ApiError, TerritoryConfigurationError) as error:
            logger.error("No se pudieron obtener las mediciones API: %s", error)
            api_records = []
            api_error_message = (
                "No se pudieron obtener las mediciones de Open-Meteo. "
                "Inténtalo de nuevo más tarde."
            )
        records_by_key = {
            (record["date"], record["zone"]): record
            for record in manual_records
        }
        for record in api_records:
            records_by_key[(record["date"], record["zone"])] = record
        records = list(records_by_key.values())
        records.sort(
            key=lambda record: datetime.strptime(
                record["date"], "%d/%m/%Y"
            ),
            reverse=True,
        )
        if zone_filter != "Todas":
            records = [record for record in records if record["zone"] == zone_filter]
        if date_filter:
            records = [record for record in records if record["date"] == date_filter]

        for record in records:
            record["alerts"] = evaluate_record(record)
            record["severity"] = alert_severity(record)
        if alerts_only:
            records = [record for record in records if record["alerts"]]
        logger.info(
            "Consulta de mediciones: zona=%s, fecha=%s, alertas=%s, total=%d",
            zone_filter,
            date_filter or "-",
            alerts_only,
            len(records),
        )

        try:
            page = max(1, int(request.args.get("page", 1)))
        except ValueError:
            page = 1
        page_size = 8
        total_pages = max(1, ceil(len(records) / page_size))
        page = min(page, total_pages)
        start = (page - 1) * page_size
        page_records = records[start:start + page_size]

        return render_template(
            "index.html",
            records=page_records,
            zones=VALID_ZONES,
            zone_filter=zone_filter,
            date_filter=date_filter,
            alerts_only=alerts_only,
            message=message,
            message_type=message_type,
            api_error_message=api_error_message,
            page=page,
            total_pages=total_pages,
            total_records=len(records),
        )

    @app.route("/estadisticas")
    def statistics():
        period = request.args.get("period", "daily")
        zone = request.args.get("zone", "Todas")
        if period not in ("daily", "weekly", "monthly", "yearly"):
            period = "daily"
        selected_zone = None if zone == "Todas" else zone
        records, api_error_message = statistics_records()
        averages = calculate_averages(records, period, selected_zone)
        logger.info(
            "Consulta de estadísticas: periodo=%s, zona=%s, filas=%d",
            period,
            zone,
            len(averages),
        )

        period_labels = {
            "daily": "Diario",
            "weekly": "Semanal",
            "monthly": "Mensual",
            "yearly": "Anual",
        }
        if period == "daily":
            def format_period(value: str) -> str:
                return datetime.strptime(value, "%Y-%m-%d").strftime("%d/%m/%Y")
        elif period == "monthly":
            def format_period(value: str) -> str:
                return datetime.strptime(value, "%Y-%m").strftime("%m/%Y")
        elif period == "yearly":
            def format_period(value: str) -> str:
                return value
        else:
            def format_period(value: str) -> str:
                year_text, week_text = value.split("-W")
                monday = datetime.strptime(f"{year_text}-W{week_text}-1", "%G-W%V-%u")
                sunday = monday.fromtimestamp(monday.timestamp() + 6 * 86400)
                return f"{monday.strftime('%d/%m/%Y')} - {sunday.strftime('%d/%m/%Y')}"

        rows = [
            {
                "period": format_period(period_key),
                "zone": zone,
                **values,
            }
            for period_key, values in reversed(list(averages.items()))
        ]
        try:
            page = max(1, int(request.args.get("page", 1)))
        except ValueError:
            page = 1
        page_size = 12
        total_pages = max(1, ceil(len(rows) / page_size))
        page = min(page, total_pages)
        start = (page - 1) * page_size
        page_rows = rows[start:start + page_size]

        return render_template(
            "statistics.html",
            rows=page_rows,
            zones=VALID_ZONES,
            zone=zone,
            period=period,
            period_labels=period_labels,
            page=page,
            total_pages=total_pages,
            total_records=len(rows),
            api_error_message=api_error_message,
        )

    @app.route("/prevision")
    def forecast():
        zone_filter = request.args.get("zone", "Todas")
        territory_filter = request.args.get("territory", "Todos")
        if zone_filter not in ("Todas", *VALID_ZONES):
            zone_filter = "Todas"
        if territory_filter not in ("Todos", *TERRITORY_NAMES):
            territory_filter = "Todos"

        forecast_rows = []
        error_message = None
        try:
            forecast_rows = fetch_current_forecasts(
                territories=configured_territories()
            )
        except (ApiConfigurationError, ApiError, TerritoryConfigurationError) as error:
            logger.error("No se pudo obtener la previsión: %s", error)
            error_message = (
                "No se pudo obtener la previsión de Open-Meteo. "
                "Inténtalo de nuevo más tarde."
            )

        if zone_filter != "Todas":
            forecast_rows = [
                row for row in forecast_rows if row["zone"] == zone_filter
            ]
        if territory_filter != "Todos":
            forecast_rows = [
                row
                for row in forecast_rows
                if row["territory"] == territory_filter
            ]

        return render_template(
            "forecast.html",
            forecast_rows=forecast_rows,
            zones=VALID_ZONES,
            territory_names=TERRITORY_NAMES,
            zone_filter=zone_filter,
            territory_filter=territory_filter,
            error_message=error_message,
        )

    @app.route("/configuracion", methods=["GET", "POST"])
    def configuration():
        message = None
        message_type = "success"
        assignments = {
            territory.name: territory.zone for territory in SPANISH_TERRITORIES
        }
        try:
            assignments = load_zone_assignments(
                app.config["TERRITORY_CONFIG_PATH"]
            )
            if request.method == "POST":
                territory_name = request.form.get("territory", "").strip()
                zone = request.form.get("zone", "").strip()
                if territory_name not in assignments or zone not in VALID_ZONES:
                    raise TerritoryConfigurationError(
                        "El territorio o la zona seleccionada no es válida"
                    )
                assignments[territory_name] = zone
                save_zone_assignments(
                    assignments,
                    app.config["TERRITORY_CONFIG_PATH"],
                )
                message = f"{territory_name} se movió a la zona {zone}."
        except TerritoryConfigurationError as error:
            logger.error("No se pudo guardar la configuración: %s", error)
            message = str(error)
            message_type = "error"

        return render_template(
            "configuration.html",
            zones=VALID_ZONES,
            assignments=assignments,
            territory_names=TERRITORY_NAMES,
            zone_counts={
                zone: sum(
                    assigned_zone == zone
                    for assigned_zone in assignments.values()
                )
                for zone in VALID_ZONES
            },
            message=message,
            message_type=message_type,
        )

    @app.route("/export/mediciones")
    def export_measurements():
        zone = request.args.get("zone", "Todas")
        records = normalized_records()
        if zone != "Todas":
            records = [record for record in records if record["zone"] == zone]
        logger.info(
            "Exportación de mediciones: zona=%s, registros=%d",
            zone,
            len(records),
        )

        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["Fecha", "Zona", "Temperatura (°C)", "Humedad (%)", "Viento (km/h)", "Lluvia (mm)"])
        for record in records:
            writer.writerow([
                record["date"], record["zone"], record["temperature"],
                record["humidity"], record["wind"], record["rain"],
            ])
        return Response(
            "\ufeff" + output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=mediciones.csv"},
        )

    @app.route("/export/estadisticas")
    def export_statistics():
        period = request.args.get("period", "daily")
        zone = request.args.get("zone", "Todas")
        if period not in ("daily", "weekly", "monthly", "yearly"):
            period = "daily"
        selected_zone = None if zone == "Todas" else zone
        records, _ = statistics_records()
        averages = calculate_averages(records, period, selected_zone)
        logger.info(
            "Exportación de estadísticas: periodo=%s, zona=%s, filas=%d",
            period,
            zone,
            len(averages),
        )

        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["Período", "Zona", "Temperatura media (°C)", "Humedad media (%)", "Viento medio (km/h)", "Lluvia media (mm)", "Registros"])
        for period_key, values in reversed(list(averages.items())):
            writer.writerow([
                period_key, zone, values["temperature"], values["humidity"],
                values["wind"], values["rain"], values["count"],
            ])
        return Response(
            "\ufeff" + output.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=estadisticas.csv"},
        )

    return app


app = create_app()


def run_web() -> None:
    app.run(host="0.0.0.0", port=5000, debug=False)


if __name__ == "__main__":
    run_web()
