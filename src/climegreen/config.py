"""Centralized configuration for ClimeGreen."""

from pathlib import Path

VALID_ZONES = ["Centro", "Norte", "Sur", "Este", "Oeste"]

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

CSV_PATH = RAW_DIR / "datos_meteorologicos_prueba.csv"
JSON_PATH = PROCESSED_DIR / "datos.json"
