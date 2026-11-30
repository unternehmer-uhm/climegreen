#===========================================
#   5. APLICACIÓN GRÁFICA CLIMEGREEN
# ==========================================
class ClimeGreenApp:
    """Aplicación principal de gestión y monitorización climática."""

    def __init__(self, root: tk.Tk, ruta_json: Path):
        self.root = root
        self.ruta_json = Path(ruta_json)
        self.datos: list[dict] = cargar_datos(self.ruta_json)

        self.root.title("ClimeGreen — Monitorización Meteorológica y Alertas")
        self.root.geometry("1120x680")
        self.root.minsize(980, 600)
        self.root.configure(bg="#F3F6F4")

        self._configurar_estilos()
        self._construir_ui()
        self._refrescar_tabla()

    def _configurar_estilos(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")

        style.configure("TFrame", background="#F3F6F4")
        style.configure("Card.TFrame", background="#FFFFFF", relief="flat")
        style.configure(
            "Header.TLabel",
            background="#1E4D2B",
            foreground="#FFFFFF",
            font=("Segoe UI", 15, "bold"),
            padding=(16, 12),
        )
        style.configure(
            "SubHeader.TLabel",
            background="#FFFFFF",
            foreground="#1E4D2B",
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "Field.TLabel",
            background="#FFFFFF",
            foreground="#2C3E35",
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "Stat.TLabel",
            background="#E8F1EC",
            foreground="#1E4D2B",
            font=("Segoe UI", 9, "bold"),
            padding=(10, 6),
        )
        style.configure(
            "Primary.TButton",
            background="#2E7D32",
            foreground="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            padding=(12, 7),
        )
        style.map("Primary.TButton", background=[("active", "#1B5E20")])

        style.configure(
            "Secondary.TButton",
            background="#E0EAE4",
            foreground="#1E4D2B",
            font=("Segoe UI", 9),
            padding=(10, 6),
        )
        style.configure(
            "Treeview",
            font=("Segoe UI", 9),
            rowheight=26,
            background="#FFFFFF",
            fieldbackground="#FFFFFF",
        )
        style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 9, "bold"),
            background="#DCE8E0",
            foreground="#1E4D2B",
        )

    def _construir_ui(self) -> None:
        header = ttk.Label(
            self.root,
            text="ClimeGreen  |  Control Climático y Protocolos de Alerta (Madrid)",
            style="Header.TLabel",
        )
        header.pack(fill="x")

        main_container = ttk.Frame(self.root, padding=14)
        main_container.pack(fill="both", expand=True)
        main_container.columnconfigure(0, weight=0)
        main_container.columnconfigure(1, weight=1)
        main_container.rowconfigure(0, weight=1)

        form_card = ttk.Frame(main_container, style="Card.TFrame", padding=16)
        form_card.grid(row=0, column=0, sticky="ns", padx=(0, 12))

        ttk.Label(
            form_card, text="Nuevo Registro Meteorológico", style="SubHeader.TLabel"
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        self.var_fecha = tk.StringVar(value=datetime.today().strftime("%d/%m/%Y"))
        self.var_zona = tk.StringVar(value=ZONAS_VALIDAS[0])
        self.var_temp = tk.StringVar()
        self.var_hum = tk.StringVar()
        self.var_viento = tk.StringVar()
        self.var_lluvia = tk.StringVar()

        campos = [
            ("Fecha (DD/MM/YYYY):", self.var_fecha, "entry"),
            ("Zona de Madrid:", self.var_zona, "combo"),
            ("Temperatura (-20 a 50 °C):", self.var_temp, "entry"),
            ("Humedad (0 a 100 %):", self.var_hum, "entry"),
            ("Viento (0 a 150 km/h):", self.var_viento, "entry"),
            ("Lluvia (>= 0 mm):", self.var_lluvia, "entry"),
        ]

        for idx, (etiqueta, variable, tipo) in enumerate(campos, start=1):
            ttk.Label(form_card, text=etiqueta, style="Field.TLabel").grid(
                row=idx * 2 - 1, column=0, columnspan=2, sticky="w", pady=(4, 2)
            )
            if tipo == "combo":
                widget = ttk.Combobox(
                    form_card,
                    textvariable=variable,
                    values=ZONAS_VALIDAS,
                    state="readonly",
                    width=28,
                )
            else:
                widget = ttk.Entry(form_card, textvariable=variable, width=31)
            widget.grid(row=idx * 2, column=0, columnspan=2, sticky="ew", pady=(0, 6))

        ttk.Button(
            form_card,
            text="Guardar y Evaluar Alertas",
            style="Primary.TButton",
            command=self._guardar_nuevo_registro,
        ).grid(row=13, column=0, columnspan=2, sticky="ew", pady=(12, 6))

        ttk.Button(
            form_card,
            text="Limpiar campos",
            style="Secondary.TButton",
            command=self._limpiar_formulario,
        ).grid(row=14, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        ttk.Separator(form_card, orient="horizontal").grid(
            row=15, column=0, columnspan=2, sticky="ew", pady=8
        )

        ttk.Button(
            form_card,
            text="Importar desde CSV...",
            style="Secondary.TButton",
            command=self._importar_csv,
        ).grid(row=16, column=0, columnspan=2, sticky="ew", pady=(4, 0))

        right_panel = ttk.Frame(main_container)
        right_panel.grid(row=0, column=1, sticky="nsew")
        right_panel.rowconfigure(1, weight=1)
        right_panel.columnconfigure(0, weight=1)

        filter_bar = ttk.Frame(right_panel, style="Card.TFrame", padding=12)
        filter_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        ttk.Label(filter_bar, text="Filtrar por zona:", style="Field.TLabel").pack(
            side="left", padx=(0, 8)
        )
        self.var_filtro_zona = tk.StringVar(value="Todas")
        combo_filtro = ttk.Combobox(
            filter_bar,
            textvariable=self.var_filtro_zona,
            values=["Todas"] + ZONAS_VALIDAS,
            state="readonly",
            width=14,
        )
        combo_filtro.pack(side="left", padx=(0, 14))
        combo_filtro.bind("<<ComboboxSelected>>", lambda _e: self._refrescar_tabla())

        self.var_solo_alertas = tk.BooleanVar(value=False)
        chk_alertas = tk.Checkbutton(
            filter_bar,
            text="Solo registros con alertas",
            variable=self.var_solo_alertas,
            bg="#FFFFFF",
            fg="#2C3E35",
            font=("Segoe UI", 9),
            command=self._refrescar_tabla,
        )
        chk_alertas.pack(side="left", padx=(0, 14))

        self.lbl_resumen = ttk.Label(filter_bar, text="", style="Stat.TLabel")
        self.lbl_resumen.pack(side="right")

        table_card = ttk.Frame(right_panel, style="Card.TFrame", padding=8)
        table_card.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        table_card.rowconfigure(0, weight=1)
        table_card.columnconfigure(0, weight=1)

        columnas = ("fecha", "zona", "temperatura", "humedad", "viento", "lluvia", "estado")
        self.tabla = ttk.Treeview(
            table_card, columns=columnas, show="headings", selectmode="browse"
        )

        encabezados = {
            "fecha": ("Fecha", 95),
            "zona": ("Zona", 85),
            "temperatura": ("Temp (°C)", 85),
            "humedad": ("Humedad (%)", 95),
            "viento": ("Viento (km/h)", 105),
            "lluvia": ("Lluvia (mm)", 95),
            "estado": ("Estado / Alertas", 240),
        }

        for col, (texto, ancho) in encabezados.items():
            self.tabla.heading(col, text=texto)
            anchor = "center" if col not in ("estado",) else "w"
            self.tabla.column(col, width=ancho, anchor=anchor)

        self.tabla.tag_configure("roja", background="#FDECEA", foreground="#991B1B")
        self.tabla.tag_configure("naranja", background="#FFF4E5", foreground="#9A3412")
        self.tabla.tag_configure("amarilla", background="#FEFCE8", foreground="#854D0E")
        self.tabla.tag_configure("normal", background="#FFFFFF", foreground="#1F2937")

        scroll_y = ttk.Scrollbar(table_card, orient="vertical", command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=scroll_y.set)
        self.tabla.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")

        self.tabla.bind("<<TreeviewSelect>>", self._mostrar_detalle_seleccion)

        alert_card = ttk.Frame(right_panel, style="Card.TFrame", padding=12)
        alert_card.grid(row=2, column=0, sticky="ew")

        ttk.Label(
            alert_card,
            text="Detalle de Protocolos y Alertas del Registro Seleccionado",
            style="SubHeader.TLabel",
        ).pack(anchor="w", pady=(0, 6))

        self.txt_detalle = tk.Text(
            alert_card,
            height=4,
            font=("Consolas", 9),
            bg="#F8FAF9",
            fg="#1F2937",
            relief="flat",
            padx=8,
            pady=6,
            state="disabled",
        )
        self.txt_detalle.pack(fill="x")
        self._escribir_detalle("Selecciona un registro de la tabla para inspeccionar sus alertas.")

    def _escribir_detalle(self, texto: str) -> None:
        self.txt_detalle.configure(state="normal")
        self.txt_detalle.delete("1.0", tk.END)
        self.txt_detalle.insert("1.0", texto)
        self.txt_detalle.configure(state="disabled")

    def _ordenar_por_fecha_desc(self, registros: list[dict]) -> list[dict]:
        def clave_fecha(reg: dict):
            try:
                return datetime.strptime(reg["fecha"], "%d/%m/%Y")
            except ValueError:
                return datetime.min

        return sorted(registros, key=clave_fecha, reverse=True)

    def _refrescar_tabla(self) -> None:
        for item in self.tabla.get_children():
            self.tabla.delete(item)

        zona_sel = self.var_filtro_zona.get()
        filtrados = filtrar_por_zona(self.datos, zona_sel)
        filtrados = self._ordenar_por_fecha_desc(filtrados)

        total_mostrados = 0
        total_con_alerta = 0

        for reg in filtrados:
            alertas = evaluar_registro(reg)
            if self.var_solo_alertas.get() and not alertas:
                continue

            total_mostrados += 1
            if alertas:
                total_con_alerta += 1
                resumen_estado = " | ".join(alertas)
                if any("ALERTA ROJA" in a for a in alertas):
                    tag = "roja"
                elif any("ALERTA NARANJA" in a for a in alertas):
                    tag = "naranja"
                else:
                    tag = "amarilla"
            else:
                resumen_estado = "Normal (sin alertas)"
                tag = "normal"

            self.tabla.insert(
                "",
                tk.END,
                values=(
                    reg.get("fecha", ""),
                    reg.get("zona", ""),
                    f"{float(reg.get('temperatura', 0)):.1f}",
                    f"{float(reg.get('humedad', 0)):.1f}",
                    f"{float(reg.get('viento', 0)):.1f}",
                    f"{float(reg.get('lluvia', 0)):.1f}",
                    resumen_estado,
                ),
                tags=(tag,),
            )

        self.lbl_resumen.configure(
            text=f"Registros: {total_mostrados}  |  Con alertas: {total_con_alerta}"
        )

    def _mostrar_detalle_seleccion(self, _event=None) -> None:
        seleccion = self.tabla.selection()
        if not seleccion:
            return

        valores = self.tabla.item(seleccion[0], "values")
        fecha, zona, temp, _hum, viento, lluvia, _estado = valores

        registro = {
            "fecha": fecha,
            "zona": zona,
            "temperatura": float(temp),
            "viento": float(viento),
            "lluvia": float(lluvia),
        }
        alertas = evaluar_registro(registro)
        bloque = formatear_bloque_alertas(alertas, zona=f"{zona} ({fecha})")
        self._escribir_detalle(bloque)

    def _guardar_nuevo_registro(self) -> None:
        fecha = self.var_fecha.get().strip()
        zona = self.var_zona.get().strip()
        temp_str = self.var_temp.get().strip().replace(",", ".")
        hum_str = self.var_hum.get().strip().replace(",", ".")
        viento_str = self.var_viento.get().strip().replace(",", ".")
        lluvia_str = self.var_lluvia.get().strip().replace(",", ".")

        errores: list[str] = []
        if not validar_fecha(fecha):
            errores.append("• Fecha inválida (usa formato DD/MM/YYYY y no futura).")
        if not validar_zona(zona, ZONAS_VALIDAS):
            errores.append(f"• Zona inválida. Permitidas: {', '.join(ZONAS_VALIDAS)}.")
        if not validar_temperatura(temp_str):
            errores.append("• Temperatura fuera de rango (-20 a 50 °C).")
        if not validar_humedad(hum_str):
            errores.append("• Humedad fuera de rango (0 a 100 %).")
        if not validar_viento(viento_str):
            errores.append("• Viento fuera de rango (0 a 150 km/h).")
        if not validar_lluvia(lluvia_str):
            errores.append("• Lluvia inválida (debe ser >= 0 mm).")

        if errores:
            messagebox.showerror("Datos no válidos", "\n".join(errores))
            return

        nuevo = {
            "fecha": fecha,
            "zona": zona,
            "temperatura": float(temp_str),
            "humedad": float(hum_str),
            "viento": float(viento_str),
            "lluvia": float(lluvia_str),
        }

        if not agregar_registro(self.datos, nuevo):
            messagebox.showwarning(
                "Registro duplicado",
                f"Ya existe un registro para la zona '{nuevo['zona']}' en la fecha {fecha}.",
            )
            return

        guardar_datos(self.ruta_json, self.datos)
        self._refrescar_tabla()
        self._limpiar_formulario(mantener_fecha_zona=True)

        alertas = evaluar_registro(nuevo)
        bloque = formatear_bloque_alertas(alertas, zona=f"{nuevo['zona']} ({fecha})")
        self._escribir_detalle(bloque)

        if alertas:
            messagebox.showwarning("Registro guardado con alertas", bloque)
        else:
            messagebox.showinfo("Registro guardado", "Registro guardado correctamente sin alertas.")

    def _limpiar_formulario(self, mantener_fecha_zona: bool = False) -> None:
        if not mantener_fecha_zona:
            self.var_fecha.set(datetime.today().strftime("%d/%m/%Y"))
            self.var_zona.set(ZONAS_VALIDAS[0])
        self.var_temp.set("")
        self.var_hum.set("")
        self.var_viento.set("")
        self.var_lluvia.set("")

    def _importar_csv(self) -> None:
        ruta_csv = filedialog.askopenfilename(
            title="Seleccionar archivo CSV meteorológico",
            filetypes=[("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*")],
        )
        if not ruta_csv:
            return

        confirmar = messagebox.askyesno(
            "Importar CSV",
            "Esta acción reemplazará el archivo datos.json actual con el contenido del CSV.\n"
            "¿Deseas continuar?",
        )
        if not confirmar:
            return

        try:
            total = convertir_dataset(ruta_csv, self.ruta_json, sobrescribir=True)
            self.datos = cargar_datos(self.ruta_json)
            self._refrescar_tabla()
            messagebox.showinfo("Importación completada", f"Se importaron {total} registros.")
        except Exception as exc:
            messagebox.showerror("Error al importar CSV", f"No se pudo importar el archivo:\n{exc}")


def lanzar_app(ruta_json: Path) -> None:
    """Inicia el bucle principal de Tkinter."""
    root = tk.Tk()
    ClimeGreenApp(root, ruta_json)
    root.mainloop()

if __name__ == "__main__":
    # Cambia "datos.json" por el nombre o ruta real de tu archivo JSON
    ruta = Path(__file__).parent / "datos.json"
    lanzar_app(ruta)
