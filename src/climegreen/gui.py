"""Tkinter graphical interface for ClimeGreen."""

from __future__ import annotations

import csv
import sys
import tkinter as tk
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from climegreen.alerts import (
    evaluate_record,
    format_alert_block,
    log_alerted_record,
)
from climegreen.config import JSON_PATH, VALID_ZONES
from climegreen.logging_config import configure_logging
from climegreen.stats import calculate_averages
from climegreen.storage import add_record, filter_by_zone, load_data, save_data
from climegreen.validations import (
    HUMIDITY_MAX,
    HUMIDITY_MIN,
    TEMP_MAX,
    TEMP_MIN,
    WIND_MAX,
    WIND_MIN,
    validate_date,
    validate_humidity,
    validate_rain,
    validate_temperature,
    validate_wind,
    validate_zone,
)


class ClimeGreenApp:
    """Main graphical application for climate measurements."""

    def __init__(self, root: tk.Tk, json_path: str | Path = JSON_PATH) -> None:
        self.root = root
        self.json_path = Path(json_path)
        self.data = load_data(self.json_path)
        self.root.title("ClimeGreen - Monitorización climática y alertas")
        self.root.geometry("1120x680")
        self.root.minsize(980, 600)
        self._build_ui()
        self._refresh_table()

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        notebook = ttk.Notebook(self.root)
        notebook.grid(row=0, column=0, sticky="nsew")
        self.notebook = notebook

        measurements_tab = ttk.Frame(notebook)
        stats_tab = ttk.Frame(notebook)
        notebook.add(measurements_tab, text="Mediciones")
        notebook.add(stats_tab, text="Estadísticas")

        measurements_tab.columnconfigure(1, weight=1)
        measurements_tab.rowconfigure(0, weight=1)
        form = ttk.Frame(measurements_tab, padding=16)
        form.grid(row=0, column=0, sticky="ns")
        panel = ttk.Frame(measurements_tab, padding=16)
        panel.grid(row=0, column=1, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(1, weight=1)

        ttk.Label(
            form, text="Nueva medición climática", font=("Segoe UI", 13, "bold")
        ).grid(row=0, column=0, columnspan=2, pady=(0, 16))
        self.date_var = tk.StringVar(value=datetime.now().strftime("%d/%m/%Y"))
        self.zone_var = tk.StringVar(value="")
        self.temperature_var = tk.StringVar()
        self.humidity_var = tk.StringVar()
        self.wind_var = tk.StringVar()
        self.rain_var = tk.StringVar()
        fields = [
            ("Fecha (DD/MM/YYYY)", self.date_var),
            ("Zona", self.zone_var),
            (f"Temperatura (°C) [{TEMP_MIN:g} a {TEMP_MAX:g}]", self.temperature_var),
            (f"Humedad (%) [{HUMIDITY_MIN:g} a {HUMIDITY_MAX:g}]", self.humidity_var),
            (f"Viento (km/h) [{WIND_MIN:g} a {WIND_MAX:g}]", self.wind_var),
            ("Lluvia (mm) [mínimo 0, sin máximo]", self.rain_var),
        ]
        for index, (label, variable) in enumerate(fields, start=1):
            ttk.Label(form, text=label).grid(
                row=index * 2 - 1, column=0, sticky="w", pady=(4, 2)
            )
            if variable is self.zone_var:
                widget = ttk.Combobox(
                    form, textvariable=variable, values=VALID_ZONES, state="readonly"
                )
            else:
                widget = ttk.Entry(form, textvariable=variable)
            widget.grid(row=index * 2, column=0, sticky="ew", pady=(0, 4))
        ttk.Button(
            form, text="Guardar y evaluar alertas", command=self._save_record
        ).grid(row=13, column=0, sticky="ew", pady=(16, 4))
        ttk.Button(form, text="Limpiar formulario", command=self._clear_form).grid(
            row=14, column=0, sticky="ew"
        )
        ttk.Button(form, text="Importar CSV", command=self._import_csv).grid(
            row=15, column=0, sticky="ew", pady=(24, 0)
        )

        self.filter_var = tk.StringVar(value="Todas")

        filter_bar = ttk.Frame(panel)
        filter_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(filter_bar, text="Filtrar por zona:").pack(side="left", padx=(0, 6))
        zone_filter = ttk.Combobox(
            filter_bar,
            textvariable=self.filter_var,
            values=["Todas", *VALID_ZONES],
            state="readonly",
            width=14,
        )
        zone_filter.pack(side="left")
        zone_filter.bind("<<ComboboxSelected>>", self._refresh_table)
        ttk.Label(filter_bar, text="Fecha:").pack(side="left", padx=(12, 6))
        self.date_filter_var = tk.StringVar(value="")
        date_filter = ttk.Entry(
            filter_bar,
            textvariable=self.date_filter_var,
            width=12,
        )
        date_filter.pack(side="left")
        date_filter.bind("<KeyRelease>", self._refresh_table)
        ttk.Button(
            filter_bar,
            text="Limpiar fecha",
            command=self._clear_date_filter,
        ).pack(side="left", padx=(4, 8))
        self.alerts_only_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            filter_bar,
            text="Solo alertas",
            variable=self.alerts_only_var,
            command=self._refresh_table,
        ).pack(side="left")
        self.summary_label = ttk.Label(filter_bar, text="")
        self.summary_label.pack(side="right")

        columns = ("date", "zone", "temperature", "humidity", "wind", "rain", "status")
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        self.root.configure(bg="#eef2f0")
        style.configure("TFrame", background="#eef2f0")
        style.configure("TLabel", background="#eef2f0", foreground="#1f2933", font=("TkDefaultFont", 9))
        style.configure("TCheckbutton", background="#eef2f0", foreground="#1f2933")
        style.configure("TButton", padding=(10, 5), font=("TkDefaultFont", 9))
        style.configure("Treeview", rowheight=26, fieldbackground="#ffffff", background="#ffffff", foreground="#1f2933", font=("TkDefaultFont", 9))
        style.configure("Treeview.Heading", background="#dce5e0", foreground="#16221c", font=("TkDefaultFont", 9, "bold"), padding=(6, 6))
        style.map("Treeview", background=[("selected", "#2d6a4f")], foreground=[("selected", "#ffffff")])
        self.table = ttk.Treeview(
            panel, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "date": "Fecha",
            "zone": "Zona",
            "temperature": "Temperatura",
            "humidity": "Humedad",
            "wind": "Viento",
            "rain": "Lluvia",
            "status": "Estado",
        }
        for column, heading in headings.items():
            self.table.heading(column, text=heading)
            self.table.column(column, width=82 if column != "status" else 260)
        col_config = [
            ("date", 118, "center", False),
            ("zone", 108, "center", False),
            ("temperature", 114, "e", False),
            ("humidity", 96, "e", False),
            ("wind", 88, "e", False),
            ("rain", 84, "e", False),
            ("status", 175, "w", False),
        ]
        for col_id, col_w, anc, str_flag in col_config:
            if col_id in headings:
                self.table.column(
                    col_id,
                    width=col_w,
                    minwidth=col_w,
                    anchor=anc,
                    stretch=str_flag,
                )
        self.table.grid(row=1, column=0, sticky="nsew")
        self.table.tag_configure("oddrow", background="#f7faf8")
        self.table.tag_configure("evenrow", background="#ffffff")
        self.table.tag_configure("alerta_roja", background="#f8d7da", foreground="#7a1f1f")
        self.table.tag_configure("alerta_naranja", background="#fde5c4", foreground="#7a451f")
        self.table.tag_configure("alerta_amarilla", background="#fff3b0", foreground="#6b5a00")
        self.table.bind("<<TreeviewSelect>>", self._show_selected)
        scrollbar = ttk.Scrollbar(panel, orient="vertical", command=self.table.yview)
        scrollbar.grid(row=1, column=1, sticky="ns")
        self.table.configure(yscrollcommand=scrollbar.set)
        self.details = tk.Text(panel, height=4, relief="solid", borderwidth=1, bg="#ffffff", fg="#1f2933", font=("TkDefaultFont", 9), padx=8, pady=6)
        self.details.insert("1.0", "Selecciona una fila de la tabla para ver el detalle y las alertas del registro.")
        self.details.configure(state="disabled")
        self.details.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self._build_stats_tab(stats_tab)
        notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

    def _build_stats_tab(self, tab: ttk.Frame) -> None:
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        controls = ttk.Frame(tab, padding=16)
        controls.grid(row=0, column=0, sticky="ew")
        ttk.Label(controls, text="Período:").pack(side="left", padx=(0, 6))
        self.stats_period_options = {
            "Diario": "daily",
            "Semanal": "weekly",
            "Mensual": "monthly",
            "Anual": "yearly",
        }
        self.stats_period_var = tk.StringVar(value="Diario")
        period_filter = ttk.Combobox(
            controls,
            textvariable=self.stats_period_var,
            values=list(self.stats_period_options),
            state="readonly",
            width=12,
        )
        period_filter.pack(side="left")

        ttk.Label(controls, text="Zona:").pack(side="left", padx=(12, 6))
        self.stats_zone_var = tk.StringVar(value="Todas")
        zone_filter = ttk.Combobox(
            controls,
            textvariable=self.stats_zone_var,
            values=["Todas", *VALID_ZONES],
            state="readonly",
            width=14,
        )
        zone_filter.pack(side="left")

        ttk.Button(controls, text="Exportar CSV", command=self._export_stats_csv).pack(
            side="left", padx=(6, 0)
        )
        period_filter.bind("<<ComboboxSelected>>", self._refresh_stats)
        zone_filter.bind("<<ComboboxSelected>>", self._refresh_stats)

        columns = ("period", "zone", "temperature", "humidity", "wind", "rain", "count")
        self.stats_table = ttk.Treeview(tab, columns=columns, show="headings")
        headings = {
            "period": "Período",
            "zone": "Zona",
            "temperature": "Temperatura media °C",
            "humidity": "Humedad media (%)",
            "wind": "Viento medio (km/h)",
            "rain": "Lluvia media (mm)",
            "count": "Registros",
        }
        for column, heading in headings.items():
            self.stats_table.heading(column, text=heading)
            self.stats_table.column(column, width=140, anchor="center")
        self.stats_table.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))

        scrollbar = ttk.Scrollbar(tab, orient="vertical", command=self.stats_table.yview)
        scrollbar.grid(row=1, column=1, sticky="ns", pady=(0, 16), padx=(0, 16))
        self.stats_table.configure(yscrollcommand=scrollbar.set)
        self._refresh_stats()

    def _on_tab_changed(self, event: object = None) -> None:
        del event
        self._refresh_stats()

    def _refresh_stats(self, event: object = None) -> None:
        del event
        if not hasattr(self, "stats_table"):
            return
        for item in self.stats_table.get_children():
            self.stats_table.delete(item)

        zone = self.stats_zone_var.get()
        selected_zone = None if zone == "Todas" else zone
        averages = calculate_averages(
            self.data,
            self.stats_period_options[self.stats_period_var.get()],
            selected_zone,
        )
        for period, values in reversed(list(averages.items())):
            self.stats_table.insert(
                "",
                "end",
                values=(
                    self._format_stats_period(period),
                    zone,
                    f"{values['temperature']:.2f}",
                    f"{values['humidity']:.2f}",
                    f"{values['wind']:.2f}",
                    f"{values['rain']:.2f}",
                    values["count"],
                ),
            )

    def _format_stats_period(self, period: str) -> str:
        internal_period = self.stats_period_options[self.stats_period_var.get()]
        try:
            if internal_period == "daily":
                return datetime.strptime(period, "%Y-%m-%d").strftime("%d/%m/%Y")
            if internal_period == "weekly":
                year_text, week_text = period.split("-W")
                monday = datetime.fromisocalendar(
                    int(year_text), int(week_text), 1
                )
                sunday = monday + timedelta(days=6)
                return (
                    f"{monday.strftime('%d/%m/%Y')} - "
                    f"{sunday.strftime('%d/%m/%Y')}"
                )
            if internal_period == "monthly":
                parsed = datetime.strptime(period, "%Y-%m")
                return parsed.strftime("%m/%Y")
            if internal_period == "yearly":
                return period
        except (TypeError, ValueError):
            pass
        return period

    def _export_stats_csv(self) -> None:
        home_dir = Path.home()
        spanish_downloads = home_dir / "Descargas"
        english_downloads = home_dir / "Downloads"
        if spanish_downloads.is_dir():
            export_dir = spanish_downloads
        elif english_downloads.is_dir():
            export_dir = english_downloads
        else:
            export_dir = spanish_downloads
            export_dir.mkdir(parents=True, exist_ok=True)
        path = filedialog.asksaveasfilename(
            title="Exportar estadísticas",
            initialdir=str(export_dir),
            initialfile="estadisticas.csv",
            defaultextension=".csv",
            filetypes=[("Archivos CSV", "*.csv")],
        )
        if not path:
            return

        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as file:
                writer = csv.writer(file)
                writer.writerow([
                    "Período",
                    "Zona",
                    "Temperatura media °C",
                    "Humedad media (%)",
                    "Viento medio (km/h)",
                    "Lluvia media (mm)",
                    "Registros",
                ])
                for item_id in self.stats_table.get_children():
                    writer.writerow(self.stats_table.item(item_id, "values"))
            messagebox.showinfo("Exportación completada", f"Estadísticas guardadas en:\n{path}")
        except OSError as error:
            messagebox.showerror("Error de exportación", str(error))

    @staticmethod
    def _normalize_date(date_text: object) -> str:
        text = str(date_text).strip()
        for date_format in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(text, date_format).strftime("%d/%m/%Y")
            except ValueError:
                continue
        return text

    def _record_from_form(self) -> dict[str, Any]:
        return {
            "date": self._normalize_date(self.date_var.get()),
            "zone": self.zone_var.get().strip(),
            "temperature": float(self.temperature_var.get().replace(",", ".")),
            "humidity": float(self.humidity_var.get().replace(",", ".")),
            "wind": float(self.wind_var.get().replace(",", ".")),
            "rain": float(self.rain_var.get().replace(",", ".")),
            "source": "manual",
        }

    def _save_record(self) -> None:
        try:
            record = self._record_from_form()
        except ValueError:
            messagebox.showerror(
                "Datos no válidos", "Todos los campos numéricos deben contener números."
            )
            return
        validators = (
            (validate_date(record["date"]), "La fecha no es válida."),
            (validate_zone(record["zone"], VALID_ZONES), "La zona no es válida."),
            (
                validate_temperature(record["temperature"]),
                "La temperatura está fuera de rango.",
            ),
            (validate_humidity(record["humidity"]), "La humedad está fuera de rango."),
            (validate_wind(record["wind"]), "El viento está fuera de rango."),
            (validate_rain(record["rain"]), "La lluvia no es válida."),
        )
        errors = [message for valid, message in validators if not valid]
        if errors:
            messagebox.showerror("Datos no válidos", "\n".join(errors))
            return
        if not add_record(self.data, record):
            messagebox.showwarning(
                "Registro duplicado", "Ya existe un registro para esa fecha y zona."
            )
            return
        alerts = evaluate_record(record)
        alert_text = format_alert_block(alerts)
        save_data(self.json_path, self.data)
        log_alerted_record(record, alerts, "gui")

        self._show_alert_popup(alerts, alert_text)
        self._write_details(format_alert_block(alerts, zone=record["zone"]))
        self._reset_fields_after_save()
        self._refresh_table()

    @staticmethod
    def _alert_row_tag(alerts: list[str]) -> str:
        if any("ALERTA ROJA" in alert.upper() for alert in alerts):
            return "alerta_roja"
        if any("ALERTA NARANJA" in alert.upper() for alert in alerts):
            return "alerta_naranja"
        if any("ALERTA AMARILLA" in alert.upper() for alert in alerts):
            return "alerta_amarilla"
        return ""

    @staticmethod
    def _matches_numeric_filter(value_raw, filter_text: str) -> bool:
        txt = filter_text.strip().replace(",", ".")
        if not txt:
            return True
        try:
            val = float(value_raw)
        except (TypeError, ValueError):
            return txt.lower() in str(value_raw).lower()

        for op in (">=", "<=", "!=", ">", "<", "="):
            if txt.startswith(op):
                num_part = txt[len(op):].strip()
                try:
                    target = float(num_part)
                except ValueError:
                    return False
                if op == ">=": return val >= target
                if op == "<=": return val <= target
                if op == "!=": return val != target
                if op == ">":  return val > target
                if op == "<":  return val < target
                if op == "=":  return val == target

        try:
            target = float(txt)
            return val == target or txt.lower() in f"{val:.1f}".lower()
        except ValueError:
            return txt.lower() in f"{val:.1f}".lower() or txt.lower() in str(value_raw).lower()

    def _refresh_table(self, event: object = None) -> None:
        del event
        for item in self.table.get_children():
            self.table.delete(item)
        records = filter_by_zone(self.data, self.filter_var.get())
        shown = 0
        with_alerts = 0
        def _norm_record(rec: dict) -> dict:
            return {
                "date": self._normalize_date(rec.get("date", rec.get("fecha", ""))),
                "zone": rec.get("zone", rec.get("zona", "")),
                "temperature": rec.get("temperature", rec.get("temperatura", "")),
                "humidity": rec.get("humidity", rec.get("humedad", "")),
                "wind": rec.get("wind", rec.get("viento", "")),
                "rain": rec.get("rain", rec.get("lluvia", "")),
            }

        def _record_date(record: dict) -> datetime:
            date_text = str(record.get("date", "")).strip()
            try:
                return datetime.strptime(date_text, "%d/%m/%Y")
            except ValueError:
                return datetime.min

        normalized_records = [
            _norm_record(raw_record)
            for raw_record in records
            if isinstance(raw_record, dict)
        ]
        normalized_records.sort(key=_record_date, reverse=True)

        date_filter = self.date_filter_var.get().strip()
        for record in normalized_records:
            if date_filter:
                normalized_filter = self._normalize_date(date_filter)
                if record.get("date") != normalized_filter:
                    continue

            alerts = evaluate_record(record)

            if self.alerts_only_var.get() and not alerts:
                continue
            shown += 1
            with_alerts += bool(alerts)
            alert_tag = self._alert_row_tag(alerts)
            tag_name = alert_tag or (
                "evenrow" if len(self.table.get_children()) % 2 == 0 else "oddrow"
            )
            self.table.insert(
                "",
                "end",
                tags=(tag_name,),
                values=(
                    record.get("date", ""),
                    record.get("zone", ""),
                    record.get("temperature", ""),
                    record.get("humidity", ""),
                    record.get("wind", ""),
                    record.get("rain", ""),
                    " | ".join(alerts) if alerts else "Normal",
                ),
            )
        self.summary_label.configure(
            text=f"Registros: {shown} | Con alertas: {with_alerts}"
        )
        self._refresh_stats()

    def _clear_date_filter(self) -> None:
        self.date_filter_var.set("")
        self._refresh_table()

    def _show_selected(self, event: object = None) -> None:
        del event
        selection = self.table.selection()
        if not selection:
            return
        values = self.table.item(selection[0], "values")
        record = {
            "date": values[0],
            "zone": values[1],
            "temperature": values[2],
            "humidity": values[3],
            "wind": values[4],
            "rain": values[5],
        }
        self._write_details(
            format_alert_block(
                evaluate_record(record), zone=f"{values[1]} ({values[0]})"
            )
        )

    def _write_details(self, text: str) -> None:
        self.details.configure(state="normal")
        self.details.delete("1.0", tk.END)
        self.details.insert("1.0", text)
        self.details.configure(state="disabled")

    def _show_alert_popup(self, alerts: list[str], alert_text: str) -> None:
        popup = tk.Toplevel(self.root)
        popup.title("Alertas activadas" if alerts else "Registro guardado")
        popup.resizable(False, False)
        popup.transient(self.root)

        frame = ttk.Frame(popup, padding=20)
        frame.grid(row=0, column=0, sticky="nsew")
        ttk.Label(
            frame,
            text="ALERTAS ACTIVADAS" if alerts else "REGISTRO GUARDADO",
            font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 10))
        ttk.Label(
            frame,
            text=alert_text,
            justify="left",
            wraplength=480,
        ).grid(row=1, column=0, sticky="w")
        ttk.Button(frame, text="Aceptar", command=popup.destroy).grid(
            row=2, column=0, sticky="e", pady=(16, 0)
        )

        popup.update_idletasks()
        width = popup.winfo_reqwidth()
        height = popup.winfo_reqheight()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2
        popup.geometry(f"{width}x{height}+{x}+{y}")
        popup.lift()
        popup.focus_force()
        popup.grab_set()

    def _reset_fields_after_save(self) -> None:
        self.zone_var.set("")
        for variable in (
            self.temperature_var,
            self.humidity_var,
            self.wind_var,
            self.rain_var,
        ):
            variable.set("")

    def _clear_form(self) -> None:
        self.date_var.set(datetime.now().strftime("%d/%m/%Y"))
        self.zone_var.set("")
        for variable in (
            self.temperature_var,
            self.humidity_var,
            self.wind_var,
            self.rain_var,
        ):
            variable.set("")
        self._write_details(
            "Selecciona una fila de la tabla para ver el detalle y las alertas del registro."
        )

    def _close_app(self) -> None:
        """Close the application and release its Tkinter resources."""
        self.root.destroy()

    def _import_csv(self) -> None:
        csv_path = filedialog.askopenfilename(
            filetypes=[("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*")]
        )
        if not csv_path:
            return
        try:
            records: list[dict[str, Any]] = []
            with Path(csv_path).open("r", encoding="utf-8-sig", newline="") as file:
                for row in csv.DictReader(file):
                    records.append(
                        {
                            "date": self._normalize_date(row["fecha"]),
                            "zone": row["zona"],
                            "temperature": float(row["temperatura_media_c"]),
                            "humidity": float(row["humedad_pct"]),
                            "wind": float(row["viento_kmh"]),
                            "rain": float(row["precipitacion_mm"]),
                        }
                    )
            save_data(self.json_path, records)
            self.data = load_data(self.json_path)
            self._refresh_table()
            messagebox.showinfo(
                "Importación completada", f"Se importaron {len(records)} registros."
            )
        except (OSError, ValueError, KeyError) as error:
            messagebox.showerror("Error de importación", str(error))


def launch_app(json_path: str | Path = JSON_PATH) -> None:
    """Start the Tkinter event loop."""
    configure_logging()
    root = tk.Tk()
    root.report_callback_exception = _report_callback_exception
    app = ClimeGreenApp(root, json_path)
    root.protocol("WM_DELETE_WINDOW", app._close_app)
    root.mainloop()


def _report_callback_exception(exc, value, tb) -> None:
    """Prevent unexpected Tk callback errors from terminating the application silently."""
    del exc, tb
    messagebox.showerror("Error inesperado", f"{type(value).__name__}: {value}")


if __name__ == "__main__":
    launch_app()
