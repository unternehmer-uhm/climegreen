# CLIMEGREEN — Sistema de Monitorización Climática Urbana

![Estado](https://img.shields.io/badge/estado-MVP-yellow) ![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![Tests](https://img.shields.io/badge/tests-pytest-green)

Aplicación de terminal (MVP) desarrollada para el **Departamento de Resiliencia Urbana y Smart City** del Ayuntamiento. Permite a los técnicos de distrito digitalizar las mediciones meteorológicas manuales de parques históricos y huertos urbanos, validar la calidad de los datos, almacenarlos de forma persistente en JSON sin pérdida de información y activar alertas tempranas para los departamentos de Obras y Movilidad.

---

## Características principales

| # | Característica | Descripción |
|:-:|---|---|
| 1 | **Registro guiado y validado** | Captura de fecha (`AAAA-MM-DD`), zona geográfica, temperatura (°C), humedad (%), viento (km/h) y lluvia (mm) con control de tipos, rangos lógicos y reintentos automáticos ante entradas erróneas. |
| 2 | **Prevención de duplicados** | Detecta si ya existe una medición para la misma fecha y zona, solicitando confirmación explícita antes de sobrescribir. |
| 3 | **Persistencia segura en JSON** | Lee el histórico inicial (`data/clima_historico.json`) y añade nuevos registros sin borrar los anteriores. |
| 4 | **Alertas tempranas** | Evalúa automáticamente umbrales de riesgo (amarillo y rojo) por calor, viento y lluvia. |
| 5 | **Consulta y estadísticas por zona** | Filtra registros por distrito o zona y calcula métricas básicas (temperatura media/máxima, humedad media, viento máximo y lluvia acumulada). |
| 6 | **Trazabilidad mediante logs** | Registra las operaciones y alertas activadas en `logs/climegreen.log`. |
| 7 | **Pruebas unitarias** | Batería de tests automáticos con pytest para verificar validaciones, alertas y persistencia. |

---

## Estructura del proyecto

```text
climegreen/
├── data/
│   ├── raw/                   # Dataset original (CSV)
│   └── processed/             # JSON generado (no versionado)
├── logs/
│   └── climegreen.log         # Registro de eventos (generado al ejecutar)
├── scripts/
│   └── convert_dataset.py     # CSV to JSON conversion
├── src/
│   └── climegreen/            # Paquete principal (src-layout)
│       ├── __init__.py
│       ├── alerts.py          # Weather alert logic
│       ├── storage.py         # JSON persistence, filtering, and duplicates
│       ├── config.py          # Paths and valid zones
│       ├── gui.py             # Tkinter graphical interface
│       ├── cli.py             # Command-line interface
│       └── validations.py     # Date, text, and numeric validation
├── tests/                     # Pruebas unitarias con pytest
│   ├── test_alerts.py
│   ├── test_storage.py
│   └── test_validations.py
├── main.py                    # Lanzador compatible de la consola
├── pyproject.toml             # Configuración del paquete y de pytest
├── .gitignore                 # Exclusiones de Git (venv, cache, logs)
├── requirements.txt           # Dependencias externas del proyecto
└── README.md                  # Documentación del proyecto
```

---

## Requisitos e instalación

### 1. Clonar el repositorio

```bash
git clone <URL_DEL_REPOSITORIO>
cd climegreen
```

### 2. Crear y activar el entorno virtual

**Linux / WSL / macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows (PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. (Opcional) Instalar el paquete en modo editable

Con el *src-layout*, esta instalación permite importar `climegreen` desde cualquier ubicación y ejecutar los tests sin configurar `PYTHONPATH`:

```bash
pip install -e ".[dev]"
```

### Reglas de despliegue

`pyproject.toml` es la fuente principal de configuración del paquete y de sus
dependencias. Es compatible con `pip` y `uv`; no es un archivo exclusivo de
`uv`. `setuptools` actúa como backend de construcción del paquete.

#### Instalación de producción con `pip`

Para instalar el paquete y únicamente sus dependencias de ejecución:

```bash
pip install .
```

Para una instalación editable durante el desarrollo, incluyendo `pytest`:

```bash
pip install -e ".[dev]"
```

#### Instalación con `requirements.txt`

`requirements.txt` se conserva como alternativa para entornos que necesiten
instalar directamente una lista de dependencias con `pip`:

```bash
pip install -r requirements.txt
```

Este archivo incluye también `pytest`, por lo que no es necesario ejecutar
además `pip install -e ".[dev]"` salvo que se necesite instalar el paquete
editablemente. En un despliegue nuevo se debe elegir uno de los flujos y evitar
mezclar ambas instalaciones sin una razón concreta.

#### Instalación con `uv`

Para instalar el proyecto y sus dependencias de ejecución con `uv`:

```bash
uv pip install .
```

Para instalarlo en modo editable con las dependencias de desarrollo:

```bash
uv pip install -e ".[dev]"
```

Si se utiliza `uv` como gestor del entorno completo, puede sincronizarse el
proyecto con:

```bash
uv sync --extra dev
```

#### Procedimiento recomendado de despliegue

1. Crear un entorno virtual limpio.
2. Activarlo antes de instalar el proyecto.
3. Instalar con `pip install .` para producción o con
   `pip install -e ".[dev]"` para desarrollo y pruebas.
4. Ejecutar las pruebas antes de iniciar la aplicación:

   ```bash
   python -m pytest -v
   ```

5. Arrancar la interfaz de consola desde la raíz del proyecto:

   ```bash
   uv run climegreen
   ```

   El archivo `main.py` se conserva como lanzador compatible:

   ```bash
   python main.py
   ```

   Para iniciar la interfaz gráfica:

   ```bash
   uv run climegreen-gui
   ```

No se deben versionar el entorno virtual, los logs generados ni los datos
procesados locales. Las variables sensibles o específicas del entorno deben
configurarse fuera del repositorio, tomando `.env.example` como referencia.

---

## Uso de la aplicación

Ejecuta el programa principal desde la raíz del proyecto con el entorno virtual activado:

```bash
uv run climegreen
```

### Opciones del menú principal

| Opción | Descripción |
|:------:|---|
| **1** — Registrar medición | Solicita fecha, zona, temperatura (°C), humedad (%), viento (km/h) y lluvia (mm). Si algún dato es inválido, muestra el error y vuelve a pedirlo. Al guardar, informa si se ha activado alguna alerta. |
| **2** — Consultar por zona | Busca mediciones por nombre de zona o distrito (o deja el campo vacío para listar todo el histórico) y muestra un resumen estadístico de los registros filtrados. |
| **3** — Salir | Cierra la aplicación de forma segura. |

---

## Ejemplo de flujo en consola

```text
==========================================
  CLIMEGREEN - RESILIENCIA URBANA
==========================================
1. Registrar medición
2. Consultar por zona
3. Salir
Elige una opción (1-3): 1

--- REGISTRAR MEDICIÓN MANUAL ---
Fecha (AAAA-MM-DD): 2026-11-25
Zona (ej. Parque del Retiro): Parque del Retiro
Temperatura (°C): 41.2
Humedad (%): 115
  [Error] Humedad fuera de rango (0.0 a 100.0). Recibido: 115.0. Inténtalo de nuevo.
Humedad (%): 35
Viento (km/h): 18
Lluvia (mm): 0

Registro guardado correctamente.

*** PROTOCOLOS DE ALERTA ACTIVADOS ***
  - ALERTA ROJA CALOR: Temperatura extrema (41.2 °C >= 40 °C).
```

---

## Reglas de validación y umbrales de alerta

### Rangos válidos de entrada

| Campo | Formato / Rango |
|---|---|
| Fecha | `AAAA-MM-DD` (fecha válida de calendario) |
| Temperatura | −25.0 a 55.0 °C |
| Humedad | 0.0 a 100.0 % |
| Viento | 0.0 a 200.0 km/h |
| Lluvia | 0.0 a 500.0 mm |

### Umbrales de activación de alertas

| Fenómeno | Alerta amarilla | Alerta roja |
|---|:---:|:---:|
| Calor | ≥ 35.0 °C | ≥ 40.0 °C |
| Viento | ≥ 50.0 km/h | ≥ 70.0 km/h |
| Lluvia | ≥ 15.0 mm | ≥ 30.0 mm |

---

## Pruebas unitarias

Para ejecutar la batería de tests automáticos con pytest:

```bash
pytest -v
```

---

## Equipo y reparto de módulos

| Persona | Módulo | Responsabilidad |
|:---:|---|---|
| 1 | `src/climegreen/validations.py` | Validation of dates, text, and numeric ranges |
| 2 | `src/climegreen/storage.py` + `data/` | JSON persistence, filtering, and duplicate control |
| 3 | `src/climegreen/alerts.py` + `logs/` | Alert thresholds and event logging |
| 4 | `src/climegreen/cli.py`, `src/climegreen/gui.py` + `tests/` | Interfaces, integración y pruebas |

---

## Dataset meteorológico y almacenamiento

### Características del dataset

El proyecto incorpora un dataset meteorológico de prueba
correspondiente a Madrid durante el año 2025.

- Archivo CSV: `data/raw/datos_meteorologicos_prueba.csv`.
- Archivo JSON: `data/processed/datos.json`.
- Periodo: del 01/01/2025 al 31/12/2025.
- Total de registros: 1.825.
- Frecuencia: diaria.
- Registros por zona: 365.
- Zonas válidas: Centro, Norte, Sur, Este y Oeste.

Los datos por zona son simulados a partir del dataset inicial
de Madrid con fines educativos. No representan mediciones
meteorológicas oficiales de cada zona.

### Estructura de los registros

| Campo | Descripción | Unidad |
|---|---|---|
| `date` | Fecha de la medición | AAAA-MM-DD |
| `zone` | Zona geográfica | Texto |
| `temperature` | Temperatura media diaria | °C |
| `humidity` | Humedad relativa | % |
| `wind` | Velocidad del viento | km/h |
| `rain` | Precipitación diaria | mm |

### Conversión del dataset

El script `scripts/convert_dataset.py` transforma el archivo CSV al formato
JSON utilizado por la aplicación.

Para generar el JSON inicial:

```bash
python scripts/convert_dataset.py
```

El conversor evita sobrescribir un histórico existente.

### Módulo de almacenamiento

El módulo `storage.py` proporciona las siguientes funciones:

| Función | Responsabilidad |
|---|---|
| `load_data()` | Lectura del JSON y gestión de errores. |
| `save_data()` | Escritura segura y copia de seguridad. |
| `add_record()` | Incorporación de registros y rechazo de duplicados. |
| `filter_by_zone()` | Consulta de registros por zona geográfica. |

Cada registro se identifica mediante la combinación de fecha
y zona, permitiendo almacenar mediciones de distintas zonas
en un mismo día.

### Pruebas del módulo de almacenamiento

El archivo `tests/test_almacenamiento.py` contiene ocho
pruebas unitarias que verifican la lectura, escritura,
persistencia, gestión de errores, copias de seguridad,
prevención de duplicados y filtrado por zonas.

Para ejecutar las pruebas:

```bash
python -m pytest tests/test_almacenamiento.py -v
```

Las pruebas utilizan archivos temporales para evitar
modificar el histórico meteorológico.
