"""Public Flask interface for ClimeGreen."""

from __future__ import annotations

import csv
import io
import logging
from datetime import datetime
from math import ceil
from pathlib import Path

from flask import Flask, Response, redirect, render_template, request, url_for

from .alerts import evaluate_record, log_alerted_record
from .api_client import ApiConfigurationError, ApiError
from .config import JSON_PATH, TERRITORY_CONFIG_PATH, VALID_ZONES
from .forecast import (
    fetch_current_forecasts,
    fetch_measurement_records,
)
from .ingestion import ingest_current_weather
from .logging_config import configure_logging
from .stats import calculate_averages
from .storage import add_record, load_data, record_identity, save_data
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

    def date_for_input(value: object) -> str:
        text = str(value).strip()
        for date_format in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(text, date_format).strftime("%Y-%m-%d")
            except ValueError:
                continue
        return ""

    def regions_by_zone() -> dict[str, list[str]]:
        options = {zone: [] for zone in VALID_ZONES}
        for territory in configured_territories():
            options.setdefault(territory.zone, []).append(territory.name)
        return options

    def normalize_record(record: dict) -> dict:
        zone = str(record.get("zone", record.get("zona", ""))).strip()
        region = str(record.get("region", "")).strip() or zone
        raw_source = record.get("source")
        source_legacy = not raw_source
        source = str(raw_source or "manual").strip()
        if source == "open-meteo":
            source_label = "API (open-meteo)"
        elif source == "manual":
            source_label = "Manual*" if source_legacy else "Manual"
        else:
            source_label = source

        date_text = normalize_date(record.get("date", record.get("fecha", "")))
        observed_at = str(record.get("observed_at", "")).strip()
        has_observed_at = bool(observed_at)
        parsed_observed_at = None
        if observed_at:
            try:
                parsed_observed_at = datetime.fromisoformat(
                    observed_at.replace("Z", "+00:00")
                )
                parsed_observed_at = parsed_observed_at.replace(tzinfo=None)
            except ValueError:
                parsed_observed_at = None
        try:
            registered_date = datetime.strptime(date_text, "%d/%m/%Y")
        except ValueError:
            registered_date = datetime.min
        if parsed_observed_at is None:
            parsed_observed_at = registered_date

        item = {
            "record_key": record_identity(record),
            "date": (
                datetime.strptime(date_text, "%d/%m/%Y").strftime(
                    "%d/%m/%Y"
                )
                if date_text
                else registered_date.strftime("%d/%m/%Y")
            ),
            "display_date": (
                (
                    datetime.strptime(date_text, "%d/%m/%Y").strftime(
                        "%d/%m/%Y"
                    )
                    + parsed_observed_at.strftime(" %H:%M")
                )
                if has_observed_at
                else registered_date.strftime("%d/%m/%Y")
            ),
            "zone": zone,
            "region": region,
            "zone_region": f"{zone} ({region})",
            "source": source,
            "source_label": source_label,
            "source_legacy": source_legacy,
            "temperature": record.get(
                "temperature", record.get("temperatura", "")
            ),
            "humidity": record.get("humidity", record.get("humedad", "")),
            "wind": record.get("wind", record.get("viento", "")),
            "rain": record.get("rain", record.get("lluvia", "")),
            "_date": registered_date,
        }
        return item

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

    def alert_badges(record: dict) -> list[dict[str, str]]:
        badges = []
        for alert in evaluate_record(record):
            alert_upper = alert.upper()
            if "ALERTA ROJA" in alert_upper:
                severity = "red"
            elif "ALERTA NARANJA" in alert_upper:
                severity = "orange"
            elif "ALERTA AMARILLA" in alert_upper:
                severity = "yellow"
            else:
                severity = "normal"
            badges.append({"text": alert, "severity": severity})
        return badges

    def normalized_records() -> list[dict]:
        records = load_data(app.config["JSON_PATH"])
        normalized = [
            normalize_record(record)
            for record in records
            if isinstance(record, dict)
        ]
        return sorted(normalized, key=lambda item: item["_date"], reverse=True)

    def cached_forecast_rows() -> list[dict]:
        rows = []
        for record in normalized_records():
            if record["source"] != "open-meteo":
                continue
            rows.append(
                {
                    "territory": record["region"],
                    "zone": record["zone"],
                    "display_time": record["display_date"],
                    "condition": "Caché local",
                    "temperature": record["temperature"],
                    "temperature_unit": "°C",
                    "apparent_temperature": "N/D",
                    "apparent_temperature_unit": "",
                    "humidity": record["humidity"],
                    "humidity_unit": "%",
                    "precipitation": record["rain"],
                    "precipitation_unit": "mm",
                    "rain": record["rain"],
                    "rain_unit": "mm",
                    "wind_speed": record["wind"],
                    "wind_speed_unit": "km/h",
                    "source_label": record["source_label"],
                }
            )
        return rows

    def latest_ingest_label() -> str:
        latest = None
        for record in load_data(app.config["JSON_PATH"]):
            if (record.get("source") or "manual") != "open-meteo":
                continue
            observed_at = str(record.get("observed_at", "")).strip()
            if not observed_at:
                continue
            try:
                parsed = datetime.fromisoformat(
                    observed_at.replace("Z", "+00:00")
                ).replace(tzinfo=None)
            except ValueError:
                continue
            if latest is None or parsed > latest:
                latest = parsed
        return latest.strftime("%d/%m/%y %H:%M") if latest else "—"

    def statistics_records() -> tuple[list[dict], str | None]:
        records = normalized_records()
        records_by_key = {
            record_identity(record): record
            for record in records
        }
        return list(records_by_key.values()), None

    @app.route("/", methods=["GET", "POST"])
    def index():
        message = None
        message_type = "success"
        api_error_message = None
        form_values = request.form
        if request.method == "POST":
            record = {
                "date": normalize_date(request.form.get("date", "")),
                "zone": request.form.get("zone", "").strip(),
                "region": request.form.get("region", "").strip(),
                "temperature": request.form.get("temperature", ""),
                "humidity": request.form.get("humidity", ""),
                "wind": request.form.get("wind", ""),
                "rain": request.form.get("rain", ""),
                "source": "manual",
                "observed_at": datetime.now().strftime("%Y-%m-%dT%H:%M"),
            }
            try:
                record["temperature"] = float(str(record["temperature"]).replace(",", "."))
                record["humidity"] = float(str(record["humidity"]).replace(",", "."))
                record["wind"] = float(str(record["wind"]).replace(",", "."))
                record["rain"] = float(str(record["rain"]).replace(",", "."))
            except ValueError:
                record = {}

            if not record:
                logger.warning(
                    "Formulario rechazado: campos numéricos inválidos",
                    extra={"context": {"route": "/"}},
                )
                message = "Todos los campos numéricos deben contener números."
                message_type = "error"
            else:
                validations = (
                    (validate_date(record["date"]), "La fecha no es válida."),
                    (validate_zone(record["zone"], VALID_ZONES), "La zona no es válida."),
                    (bool(record["region"]), "La región no puede estar vacía."),
                    (validate_temperature(record["temperature"]), "La temperatura está fuera de rango."),
                    (validate_humidity(record["humidity"]), "La humedad está fuera de rango."),
                    (validate_wind(record["wind"]), "El viento está fuera de rango."),
                    (validate_rain(record["rain"]), "La lluvia no es válida."),
                )
                errors = [text for valid, text in validations if not valid]
                if errors:
                    logger.warning(
                        "Formulario rechazado",
                        extra={
                            "context": {
                                "route": "/",
                                "errors": errors,
                            }
                        },
                    )
                    message = " ".join(errors)
                    message_type = "error"
                else:
                    data = load_data(app.config["JSON_PATH"])
                    if add_record(data, record):
                        save_data(app.config["JSON_PATH"], data)
                        alerts = evaluate_record(record)
                        log_alerted_record(record, alerts, "web")
                        logger.info(
                            "Registro guardado",
                            extra={
                                "context": {
                                    "route": "/",
                                    "zone": record["zone"],
                                    "date": record["date"],
                                }
                            },
                        )
                        message = "Registro guardado correctamente." if not alerts else "Registro guardado con alertas activadas: " + " | ".join(alerts)
                        message_type = "warning" if alerts else "success"
                        form_values = {}
                    else:
                        logger.warning(
                            "Registro duplicado rechazado",
                            extra={
                                "context": {
                                    "route": "/",
                                    "zone": record["zone"],
                                    "date": record["date"],
                                }
                            },
                        )
                        message = "Ya existe un registro para esa fecha y zona."
                        message_type = "error"

        zone_filter = request.args.get("zone", "Todas")
        region_filter = request.args.get("region", "Todas")
        date_from = date_for_input(
            request.args.get("date_from")
            or request.args.get("date", "")
        )
        date_to = date_for_input(
            request.args.get("date_to")
            or request.args.get("date", "")
        )
        alerts_only = request.args.get("alerts") == "1"
        region_options = regions_by_zone()
        if zone_filter != "Todas":
            available_regions = region_options.get(zone_filter, [])
            if region_filter != "Todas" and region_filter not in available_regions:
                region_filter = "Todas"
        elif region_filter != "Todas":
            all_regions = {
                region
                for regions in region_options.values()
                for region in regions
            }
            if region_filter not in all_regions:
                region_filter = "Todas"

        records = normalized_records()
        records.sort(key=lambda record: record["_date"], reverse=True)
        if zone_filter != "Todas":
            records = [record for record in records if record["zone"] == zone_filter]
        if region_filter != "Todas":
            records = [
                record
                for record in records
                if record["region"] == region_filter
            ]
        if date_from:
            from_date = datetime.strptime(date_from, "%Y-%m-%d").date()
            records = [
                record
                for record in records
                if record["_date"].date() >= from_date
            ]
        if date_to:
            to_date = datetime.strptime(date_to, "%Y-%m-%d").date()
            records = [
                record
                for record in records
                if record["_date"].date() <= to_date
            ]

        for record in records:
            record["alerts"] = evaluate_record(record)
            record["alert_badges"] = alert_badges(record)
            record["severity"] = alert_severity(record)
        if alerts_only:
            records = [record for record in records if record["alerts"]]
        logger.info(
            "Consulta de mediciones realizada",
            extra={
                "context": {
                    "zone": zone_filter,
                    "region": region_filter,
                    "date_from": date_from or "-",
                    "date_to": date_to or "-",
                    "alerts_only": alerts_only,
                    "records": len(records),
                }
            },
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
            region_filter=region_filter,
            date_from=date_from,
            date_to=date_to,
            alerts_only=alerts_only,
            message=message,
            message_type=message_type,
            api_error_message=api_error_message,
            page=page,
            total_pages=total_pages,
            total_records=len(records),
            last_ingest=latest_ingest_label(),
            form_values=form_values,
            form_date=date_for_input(form_values.get("date", "")),
            regions_by_zone=region_options,
        )

    @app.route("/ingesta-automatica", methods=["POST"])
    def automatic_ingestion():
        result = ingest_current_weather(
            json_path=app.config["JSON_PATH"],
        )
        if result["status"] == "cache":
            message = (
                "API temporalmente limitada; se muestran datos "
                "de la caché local."
            )
            status = "warning"
        else:
            message = (
                "Ingesta automática completada: "
                f"{result['inserted']} insertados, "
                f"{result['updated']} actualizados, "
                f"{result['unchanged']} sin cambios."
            )
            status = "success"
        return redirect(
            url_for(
                "forecast",
                ingestion_status=status,
                ingestion_message=message,
            )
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
            "Consulta de estadísticas realizada",
            extra={
                "context": {
                    "period": period,
                    "zone": zone,
                    "rows": len(averages),
                }
            },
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
        region_filter = request.args.get(
            "region",
            request.args.get("territory", "Todas"),
        )
        date_from = date_for_input(request.args.get("date_from", ""))
        date_to = date_for_input(request.args.get("date_to", ""))
        if zone_filter not in ("Todas", *VALID_ZONES):
            zone_filter = "Todas"
        region_options = regions_by_zone()
        available_regions = (
            region_options.get(zone_filter, [])
            if zone_filter != "Todas"
            else [
                region
                for regions in region_options.values()
                for region in regions
            ]
        )
        if region_filter != "Todas" and region_filter not in available_regions:
            region_filter = "Todas"

        forecast_rows = []
        error_message = None
        ingestion_message = request.args.get("ingestion_message")
        ingestion_status = request.args.get("ingestion_status")
        last_ingest = latest_ingest_label()
        try:
            forecast_rows = cached_forecast_rows()
        except (ApiConfigurationError, ApiError, TerritoryConfigurationError) as error:
            logger.error(
                "No se pudo obtener la previsión",
                extra={
                    "context": {
                        "operation": "current_forecast",
                        "error": str(error),
                    }
                },
            )
            error_message = (
                "No se pudo obtener la previsión de Open-Meteo. "
                "Inténtalo de nuevo más tarde."
            )

        if zone_filter != "Todas":
            forecast_rows = [
                row for row in forecast_rows if row["zone"] == zone_filter
            ]
        if region_filter != "Todas":
            forecast_rows = [
                row
                for row in forecast_rows
                if row["territory"] == region_filter
            ]
        if date_from:
            from_date = datetime.strptime(date_from, "%Y-%m-%d").date()
            forecast_rows = [
                row
                for row in forecast_rows
                if datetime.strptime(
                    row["display_time"][:10],
                    "%d/%m/%Y",
                ).date() >= from_date
            ]
        if date_to:
            to_date = datetime.strptime(date_to, "%Y-%m-%d").date()
            forecast_rows = [
                row
                for row in forecast_rows
                if datetime.strptime(
                    row["display_time"][:10],
                    "%d/%m/%Y",
                ).date() <= to_date
            ]

        return render_template(
            "forecast.html",
            forecast_rows=forecast_rows,
            zones=VALID_ZONES,
            territory_names=TERRITORY_NAMES,
            zone_filter=zone_filter,
            region_filter=region_filter,
            date_from=date_from,
            date_to=date_to,
            regions_by_zone=region_options,
            error_message=error_message,
            ingestion_message=ingestion_message,
            ingestion_status=ingestion_status,
            last_ingest=last_ingest,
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
            logger.error(
                "No se pudo guardar la configuración",
                extra={
                    "context": {
                        "operation": "zone_assignment",
                        "error": str(error),
                    }
                },
            )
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
            "Exportación de mediciones realizada",
            extra={
                "context": {
                    "zone": zone,
                    "records": len(records),
                }
            },
        )

        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow([
            "Fecha",
            "Zona (Región)",
            "Fuente / Origen",
            "Temperatura (°C)",
            "Humedad (%)",
            "Viento (km/h)",
            "Lluvia (mm)",
        ])
        for record in records:
            writer.writerow([
                record["display_date"],
                record["zone_region"],
                record["source_label"],
                record["temperature"],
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
            "Exportación de estadísticas realizada",
            extra={
                "context": {
                    "period": period,
                    "zone": zone,
                    "rows": len(averages),
                }
            },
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
