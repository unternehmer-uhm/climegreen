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

Requisitos mínimos:

- Python `3.10` o superior.
- `pip`, incluido con Python, o `uv` como gestor opcional.
- Tkinter instalado si se desea ejecutar la interfaz gráfica (`python3-tk` en
  Debian/Ubuntu/WSL).

### 1. Clonar el repositorio

```bash
git clone <URL_DEL_REPOSITORIO>
cd climegreen
```

### 2. Opción A: despliegue con `uv`

`uv` es opcional. Si está instalado, `pyproject.toml` declara el proyecto y
sus dependencias, mientras que `uv.lock` fija las versiones exactas. `uv sync`
crea o actualiza automáticamente `.venv` y sincroniza el entorno.

Para producción, sin herramientas de desarrollo:

```bash
uv sync
```

Para desarrollo y pruebas, incluyendo `pytest`:

```bash
uv sync --extra dev
```

No es necesario activar manualmente `.venv`; `uv run` utiliza el entorno
sincronizado:

```bash
uv run pytest -q
uv run climegreen
uv run climegreen-gui
```

Si se desea activar el entorno explícitamente en Linux, WSL o macOS:

```bash
source .venv/bin/activate
```

En Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 3. Opción B: despliegue estándar con `pip` y `venv`

Esta opción no requiere instalar `uv` y es suficiente para desarrollar y ejecutar
el proyecto. Crea siempre un entorno virtual aislado.

Para instalar el paquete y sus dependencias de ejecución:

```bash
python -m venv .venv
source .venv/bin/activate  # Linux, WSL o macOS
python -m pip install .
```

Para desarrollo y pruebas, instalar el extra `dev` en modo editable:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

En Windows PowerShell, activa el entorno con `.venv\Scripts\Activate.ps1`.

`requirements.txt` se conserva como alternativa para instalaciones basadas
exclusivamente en una lista de dependencias:

```bash
python -m pip install -r requirements.txt
```

Este flujo instala las dependencias, incluido `pytest`, pero no instala el
paquete `climegreen` en modo editable. Para importar el paquete desde otras
ubicaciones, usa `python -m pip install -e ".[dev]"`.

### Reglas de despliegue

- `pip` y `venv` son el flujo universal; no es necesario instalar `uv`.
- `uv sync --extra dev` y `uv sync` son el flujo equivalente para quienes
  trabajen con `uv`.
- Con `pip`, activa `.venv` y ejecuta los comandos mediante `python -m`.
- Con `uv`, usa `uv run <comando>` sin necesidad de activar `.venv`.
- No edites `uv.lock` manualmente; actualízalo con `uv lock` cuando cambien las
  dependencias.
- `pyproject.toml` debe versionarse siempre. `uv.lock` también debe versionarse
  cuando el equipo utilice el flujo con `uv`.
- No versiones `.venv/`, logs ni datos procesados locales.
- Configura los secretos fuera del repositorio tomando `.env.example` como
  referencia.
- `main.py` se mantiene como lanzador compatible. Con `pip` y el entorno
  activado:

  ```bash
  python main.py
  ```

  Con `uv`:

  ```bash
  uv run python main.py
  ```

`pyproject.toml` no es exclusivo de `uv`: también es entendido por `pip`, que
utiliza `setuptools` como backend de construcción. `requirements.txt` se
mantiene como alternativa para instalar dependencias directamente con `pip`.
Ambos flujos (`pip`/`venv` y `uv`) son válidos; el equipo puede elegir uno sin
necesidad de mezclar ambos en el mismo entorno.

### Despliegue de la interfaz gráfica

La interfaz gráfica se publica mediante el entry point `climegreen-gui` y se
basa en Tkinter. Tkinter no se instala desde `pyproject.toml`: debe estar
disponible en el sistema operativo.

En Debian, Ubuntu o WSL, instálalo con:

```bash
sudo apt update
sudo apt install python3-tk
```

En Windows, Tkinter normalmente se incluye al instalar Python desde
[python.org](https://www.python.org/downloads/). Si no está disponible,
reinstala Python habilitando el componente Tcl/Tk.

Con `uv`, sincroniza el entorno y ejecuta la GUI:

```bash
uv sync
uv run climegreen-gui
```

Con `pip` y `.venv`, instala el paquete y ejecuta el entry point:

```bash
# Con el entorno .venv activado
python -m pip install .
climegreen-gui
```

Durante el desarrollo puede instalarse en modo editable:

```bash
python -m pip install -e ".[dev]"
climegreen-gui
```

Si la aplicación se cierra inmediatamente o aparece un error relacionado con
`tkinter`, comprueba la instalación de Tkinter antes de revisar el código de
CLIMEGREEN.

### Publicar la interfaz web en Appwrite

La interfaz web se despliega como una **Function** de Appwrite con runtime
Python. Appwrite Sites no admite aplicaciones Python, así que el módulo
`src/climegreen/appwrite.py` actúa de punto de entrada: traduce cada petición
HTTP que recibe la Function a una petición WSGI y la pasa a la app Flask de
`web.py`, sin modificarla.

La configuración vive en `appwrite.json`, que usa la CLI de Appwrite:

```bash
appwrite push functions
```

También puede crearse a mano en la consola con estos valores:

| Ajuste | Valor |
|---|---|
| Runtime | `python-3.12` |
| Punto de entrada | `src/climegreen/appwrite.py` |
| Comando de compilación | `pip install -r requirements.txt appwrite && python scripts/convert_dataset.py` |
| Permisos de ejecución | `Any` |
| Scopes | `tables.read`, `rows.read`, `rows.write` |
| Variables | `CLIMEGREEN_DATABASE_ID`, `CLIMEGREEN_TABLE_ID` |

El comando de compilación genera `data/processed/datos.json` a partir del CSV,
porque ese archivo no se versiona. Hay que añadir un dominio a la Function para
que sea accesible desde el navegador.

**Guardado de mediciones en Appwrite.** El sistema de archivos de una Function
es de solo lectura, así que ahí las mediciones se guardan en una tabla de
Appwrite (TablesDB) en vez del archivo JSON. El módulo
`src/climegreen/appwrite_storage.py` ofrece las mismas tres funciones que
`web.py` usa de `storage.py` (`load_data`, `add_record`, `save_data`) y
`appwrite.py` las instala en su lugar cuando la Function tiene definidas las
variables `CLIMEGREEN_DATABASE_ID` y `CLIMEGREEN_TABLE_ID`. `storage.py` y
`web.py` no cambian: en local, sin esas variables, la app sigue usando el JSON.
La primera vez que se consulta la tabla vacía se carga el dataset generado en
la compilación.

### Previsión meteorológica de España

La interfaz web incluye una página **Previsión** que consulta la API pública
de Open-Meteo para las 50 provincias españolas, Ceuta y Melilla. Los
territorios se muestran agrupados en Norte, Sur, Este, Oeste y Centro, y
pueden filtrarse por zona o territorio.

La consulta usa `OPEN_METEO_WEATHER_BASE_URL` si está definida; si no, utiliza
`https://api.open-meteo.com/v1`. No hace falta una clave para la API pública.

La pestaña **Mediciones** muestra los datos diarios agregados por zona para
los días 20/12/2026 y 21/12/2026. Los valores se obtienen de los 52
territorios configurados y se promedian por zona.

La pestaña **Estadísticas** consulta la API Archive de Open-Meteo para los
últimos dos años, desde el mismo día hace dos años hasta el día anterior al
inicio de la aplicación. Los registros manuales se incorporan a esos cálculos
cuando no existe un registro equivalente en la API.

La pestaña **Configuración** permite mover cada provincia o ciudad autónoma
entre Norte, Sur, Este, Oeste y Centro. La asignación se guarda localmente y
se aplica a las consultas de Mediciones, Estadísticas y Previsión.

### Ingesta automática persistente

El módulo `src/climegreen/ingestion.py` añade una capa de ingesta separada de
la presentación web y conserva el historial local:

- Consulta los datos actuales de Open-Meteo.
- Agrupa las 52 provincias y ciudades autónomas por las zonas Norte, Sur,
  Este, Oeste y Centro.
- Calcula medias por zona y normaliza temperatura, humedad, viento y lluvia.
- Guarda cada lectura con `source: "open-meteo"` y `observed_at`.
- Permite que exista simultáneamente un registro manual y uno automático para
  la misma fecha y zona.
- Reemplaza la lectura automática existente al reingestar sin duplicarla.

La configuración no secreta vive en `config.json`. Las credenciales continúan
en `.env`, fuera de Git. La ingesta puede ejecutarse desde Python:

```python
from climegreen.ingestion import ingest_current_weather

result = ingest_current_weather()
print(result["inserted"], result["updated"], result["unchanged"])
```

También está disponible desde la consola con la opción **4) Ingesta
automática**. El menú incluye registro manual, consulta por zona, histórico,
ingesta y salida.

Si Open-Meteo falla por timeout, red o respuesta HTTP, la ingesta devuelve
`status: "cache"` y conserva los registros API existentes sin sobrescribirlos.
Las peticiones incluyen reintentos con User-Agent, timeout y pausas; los
errores 429 y 5xx se reintentan, mientras que otros errores HTTP se informan
sin persistir datos incompletos.

### Publicar la interfaz web en Render

El archivo `render.yaml` configura la aplicación Flask para ejecutarse con
Gunicorn en Render. Para publicarla sin ejecutar comandos en tu ordenador:

1. Sube el repositorio a GitHub.
2. En Render, crea un **Blueprint** y conecta el repositorio y la rama que
   contiene `render.yaml`.
3. Confirma la creación del servicio web. Render instalará las dependencias y
   ejecutará la aplicación; comparte la URL pública que te asigne.

La aplicación permite que cualquier visitante envíe mediciones desde el
formulario. El plan gratuito de Render usa almacenamiento efímero: los cambios
en el archivo JSON pueden perderse al reiniciar o volver a desplegar el
servicio. No lo uses para datos que deban conservarse.

---

## Uso de la aplicación

Ejecuta el programa principal desde la raíz del proyecto.

Con `uv`:

```bash
uv run climegreen
```

Con `pip`, después de activar `.venv`:

```bash
climegreen
```

También puedes usar el lanzador compatible:

```bash
python main.py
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

El archivo `tests/test_storage.py` contiene pruebas unitarias que verifican la
lectura, escritura, persistencia, gestión de errores, copias de seguridad,
prevención de duplicados y filtrado por zonas.

Para ejecutar las pruebas:

```bash
uv run pytest tests/test_storage.py -v
```

Las pruebas utilizan archivos temporales para evitar
modificar el histórico meteorológico.
