"""Configuración centralizada de ClimeGreen."""

from pathlib import Path

ZONAS_VALIDAS = [
    "Centro",
    "Norte",
    "Sur",
    "Este",
    "Oeste"
]


# Rutas del proyecto
RAIZ = Path(__file__).resolve().parents[2]

DATA_DIR = RAIZ / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

RUTA_CSV = RAW_DIR / "datos_meteorologicos_prueba.csv"
RUTA_JSON = PROCESSED_DIR / "datos.json"
