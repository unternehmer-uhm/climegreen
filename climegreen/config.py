"""Configuración centralizada de CLIMEGREEN.

Única fuente de verdad para constantes y rutas del proyecto, de modo que
ningún módulo defina duplicadamente las zonas válidas o las rutas de datos.
"""

import os
from pathlib import Path

# Raíz del proyecto (dos niveles por encima de este archivo)
RAIZ_PROYECTO = Path(__file__).resolve().parent.parent

# Zonas geográficas de Madrid admitidas por ClimeGreen.
ZONAS_VALIDAS: list[str] = [
    "Centro",
    "Norte",
    "Sur",
    "Este",
    "Oeste",
]

# Rutas de datos (configurables vía variables de entorno, ver .env.example)
RUTA_DATOS = Path(os.environ.get("CLIMEGREEN_DATA_PATH", RAIZ_PROYECTO / "data/datos.json"))
RUTA_HISTORICO_INICIAL = RAIZ_PROYECTO / "data/clima_historico.json"
RUTA_LOGS = Path(os.environ.get("CLIMEGREEN_LOG_PATH", RAIZ_PROYECTO / "logs/climegreen.log"))


def resolver_ruta_datos() -> str:
    """Devuelve la ruta del archivo JSON a utilizar.

    Prioriza el dataset principal; si no existe, usa el histórico inicial.
    """
    if RUTA_DATOS.exists():
        return str(RUTA_DATOS)
    if RUTA_HISTORICO_INICIAL.exists():
        return str(RUTA_HISTORICO_INICIAL)
    return str(RUTA_DATOS)
