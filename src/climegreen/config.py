"""Centralized configuration for ClimeGreen."""

from pathlib import Path

VALID_ZONES = ["Centro", "Norte", "Sur", "Este", "Oeste"]

ROOT = next(
    (
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "pyproject.toml").is_file()
    ),
    Path.cwd(),
)
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

CSV_PATH = RAW_DIR / "datos_meteorologicos_prueba.csv"
JSON_PATH = PROCESSED_DIR / "datos.json"
TERRITORY_CONFIG_PATH = PROCESSED_DIR / "territory_zones.json"
LOG_PATH = ROOT / "logs" / "climegreen.log"
