# Changelog

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y [Versionado Semántico](https://semver.org/lang/es/). Este proyecto está en fase MVP: hasta la versión `1.0.0` las interfaces entre módulos pueden cambiar.

## [No publicado]

### Cambiado

- Definition of Done sustituida por los siete criterios acumulativos aprobados por el equipo (integración en `main` con PR revisado por otra persona, ejecución local según README, test o prueba manual con input inválido, sin regresión, commits descriptivos, documentación actualizada y demostrable en la Sprint Review), actualizada en `CONTRIBUTING.md`, `README.md`, el tablero y las issues del Proyecto II.
- Reorganización del repositorio al patrón *src-layout* recomendado por la
  PyPA.
- `validaciones.py` trasladado a `src/climegreen/validaciones.py` y
  `alertas.py` integrado en `src/climegreen/`, unificando la copia duplicada.
- `pyproject.toml` configurado como punto de entrada del paquete con
  `setuptools`, descubrimiento de paquetes bajo `src/` y configuración de
  `pytest` para los tests ubicados en `tests/`.
- Imports actualizados en `main.py` y en los tests (`from climegreen import ...`)
  para usar el nombre completo del paquete.
- `main.py` incorpora un *path bootstrap* deliberado para poder ejecutarse sin
  instalar previamente el paquete.
- Añadido `data/processed/.gitkeep` para conservar el directorio de datos
  procesados.
- `README.md` y este changelog actualizados con la nueva estructura e
  instrucciones de instalación.

### Eliminado

- `alertas.py` de la raíz, porque era una copia duplicada de
  `src/climegreen/alertas.py`.
- `validaciones.txt`, esqueleto obsoleto ya implementado en
  `validaciones.py`.
- `PR_BODY.md`, porque su contenido queda consolidado en este changelog y se
  evita mantener dos fuentes de documentación para los mismos cambios.

### Verificado

- `pytest`: 22 tests superados.
- `python main.py`: arranque correcto del menú CLIMEGREEN.
- El cambio es estructural y no modifica la lógica de negocio.

### Instalación

- `pip install -e ".[dev]"` instala el proyecto en modo editable, sus
  dependencias de ejecución y las dependencias de desarrollo.
- `pip install -r requirements.txt` instala directamente las dependencias
  listadas en el archivo de requisitos.
- `pyproject.toml` es compatible tanto con `pip` como con `uv`; no es
  exclusivo de `uv`. El backend de construcción utilizado es `setuptools`.

### Previsto (roadmap)

- Lógica de umbrales de alerta (amarillo/rojo) por calor, viento y lluvia.
- Persistencia JSON, filtrado por zona y control de duplicados.
- Dataset inicial (mock) en JSON.
- Batería de pruebas automatizadas.
- Estadísticas básicas por zona (medias diarias/semanales/mensuales) — Sprint 2.
- Refactorización final y retrospectiva — Sprint 2.

> Nota: el detalle por módulo se consulta en el tablero de Jira (proyecto CLM), no aquí, para no duplicar fuentes de verdad.

## [0.2.0] - 2026-11-26

### Añadido

- Menú principal de consola: registro guiado con reintentos ante entradas inválidas, consulta por zona con salida en tabla y salida limpia.
- `README.md` reformateado a Markdown completo (tablas, bloques de código, estructura del proyecto).
- `CONTRIBUTING.md` con el ciclo de trabajo, estilo de commits y Definition of Done del equipo.
- `.gitignore` ampliado: cachés de Python, logs generados, IDEs y secretos locales.
- `.env.example` como plantilla para `python-dotenv`.
- `CHANGELOG.md` (este archivo) y `LICENSE` (MIT).

### Corregido

- El README documentaba un menú de 3 opciones mientras el código del trabajo en curso contempla 4; pendiente de alinear.

## [0.1.1] - 2026-11-24

### Cambiado

- Renombrado el proyecto de WEATHER CLI a **CLIMEGREEN**.
- Revisión del `README.md` y `requirements.txt` iniciales.

## [0.1.0] - 2026-11-24

### Añadido

- Repositorio inicial: `README.md`, `requirements.txt`, `.gitignore`.
- Esqueleto inicial del proyecto con las firmas de validación acordadas (PR #2).
