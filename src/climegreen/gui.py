"""Tkinter graphical interface for ClimeGreen."""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from climegreen.alerts import evaluate_record, format_alert_block
from climegreen.config import JSON_PATH, VALID_ZONES
from climegreen.storage import add_record, filter_by_zone, load_data, save_data
from climegreen.validations import (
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
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(0, weight=1)
        form = ttk.Frame(self.root, padding=16)
        form.grid(row=0, column=0, sticky="ns")
        panel = ttk.Frame(self.root, padding=16)
        panel.grid(row=0, column=1, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(2, weight=1)

        ttk.Label(
            form, text="Nueva medición climática", font=("Segoe UI", 13, "bold")
        ).grid(row=0, column=0, columnspan=2, pady=(0, 16))
        self.date_var = tk.StringVar(value=datetime.now().strftime("%d/%m/%Y"))
        self.zone_var = tk.StringVar(value=VALID_ZONES[0])
        self.temperature_var = tk.StringVar()
        self.humidity_var = tk.StringVar()
        self.wind_var = tk.StringVar()
        self.rain_var = tk.StringVar()
        fields = [
            ("Fecha (DD/MM/YYYY)", self.date_var),
            ("Zona", self.zone_var),
            ("Temperatura (°C)", self.temperature_var),
            ("Humedad (%)", self.humidity_var),
            ("Viento (km/h)", self.wind_var),
            ("Lluvia (mm)", self.rain_var),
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

        filter_bar = ttk.Frame(panel)
        filter_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(filter_bar, text="Filtrar por zona:").pack(side="left")
        self.filter_var = tk.StringVar(value="Todas")
        filter_box = ttk.Combobox(
            filter_bar,
            textvariable=self.filter_var,
            values=["Todas", *VALID_ZONES],
            state="readonly",
            width=14,
        )
        filter_box.pack(side="left", padx=8)
        filter_box.bind("<<ComboboxSelected>>", lambda _event: self._refresh_table())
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
            self.table.column(column, width=110 if column != "status" else 260)
        self.table.grid(row=2, column=0, sticky="nsew")
        self.table.bind("<<TreeviewSelect>>", self._show_selected)
        scrollbar = ttk.Scrollbar(panel, orient="vertical", command=self.table.yview)
        scrollbar.grid(row=2, column=1, sticky="ns")
        self.table.configure(yscrollcommand=scrollbar.set)
        self.details = tk.Text(panel, height=5, state="disabled")
        self.details.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))

    def _record_from_form(self) -> dict[str, Any]:
        return {
            "date": self.date_var.get().strip(),
            "zone": self.zone_var.get().strip(),
            "temperature": float(self.temperature_var.get().replace(",", ".")),
            "humidity": float(self.humidity_var.get().replace(",", ".")),
            "wind": float(self.wind_var.get().replace(",", ".")),
            "rain": float(self.rain_var.get().replace(",", ".")),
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
        save_data(self.json_path, self.data)
        alerts = evaluate_record(record)
        self._refresh_table()
        self._write_details(format_alert_block(alerts, zone=record["zone"]))
        messagebox.showwarning(
            "Alertas activadas", format_alert_block(alerts)
        ) if alerts else messagebox.showinfo(
            "Guardado", "Registro guardado correctamente."
        )

    def _refresh_table(self) -> None:
        for item in self.table.get_children():
            self.table.delete(item)
        records = filter_by_zone(self.data, self.filter_var.get())
        shown = 0
        with_alerts = 0
        for record in records:
            alerts = evaluate_record(record)
            if self.alerts_only_var.get() and not alerts:
                continue
            shown += 1
            with_alerts += bool(alerts)
            self.table.insert(
                "",
                "end",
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

    def _show_selected(self, _event: object = None) -> None:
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

    def _clear_form(self) -> None:
        self.date_var.set(datetime.now().strftime("%d/%m/%Y"))
        self.zone_var.set(VALID_ZONES[0])
        for variable in (
            self.temperature_var,
            self.humidity_var,
            self.wind_var,
            self.rain_var,
        ):
            variable.set("")

    def _import_csv(self) -> None:
        from scripts.convert_dataset import convert_dataset

        csv_path = filedialog.askopenfilename(
            filetypes=[("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*")]
        )
        if not csv_path:
            return
        try:
            total = convert_dataset(csv_path, self.json_path, overwrite=True)
            self.data = load_data(self.json_path)
            self._refresh_table()
            messagebox.showinfo(
                "Importación completada", f"Se importaron {total} registros."
            )
        except (OSError, ValueError, KeyError) as error:
            messagebox.showerror("Error de importación", str(error))


def launch_app(json_path: str | Path = JSON_PATH) -> None:
    """Start the Tkinter event loop."""
    root = tk.Tk()
    ClimeGreenApp(root, json_path)
    root.mainloop()
