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
climegreen/                      # Paquete principal de la aplicación
├── __init__.py                  # Metadatos del paquete (versión)
├── __main__.py                  # Permite: python -m climegreen
├── config.py                    # Zonas válidas y rutas (fuente única de verdad)
├── core/                        # Lógica de negocio (sin dependencias de UI)
│   ├── __init__.py              # Reexporta la API pública del core
│   ├── validaciones.py          # Validación de fechas, zonas y rangos numéricos
│   ├── almacenamiento.py        # Lectura/escritura JSON, duplicados y filtrado
│   └── alertas.py               # Umbrales y evaluación de alertas meteorológicas
├── ui/                          # Capa de presentación
│   ├── __init__.py
│   └── cli.py                   # Menú interactivo de consola (orquestación)
└── scripts/                     # Utilidades de desarrollo/datos
    ├── __init__.py
    └── convertir_dataset.py     # Conversión CSV -> JSON (usa escribir_json)

data/                            # Dataset (datos.json, raw/*.csv)
tests/                           # Pruebas pytest (importan climegreen.core.*)
main.py                          # Lanzador: python main.py
pyproject.toml                   # Configuración del paquete y herramientas
conftest.py                      # Soporte de imports para pytest
logs/climegreen.log              # Registro de eventos (generado al ejecutar)
```
