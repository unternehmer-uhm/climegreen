"""Centralized configuration for ClimeGreen."""

import json
from pathlib import Path
from typing import Any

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
PROJECT_CONFIG_PATH = ROOT / "config.json"


def load_project_config(
    config_path: str | Path = PROJECT_CONFIG_PATH,
) -> dict[str, Any]:
    """Load external project settings and return validated defaults."""
    path = Path(config_path)
    defaults: dict[str, Any] = {
        "ingestion": {
            "source": "open-meteo",
            "update_interval_minutes": 60,
        },
        "zones": VALID_ZONES,
        "thresholds": {
            "temperature": 35,
            "wind": 60,
            "rain": 20,
        },
    }
    try:
        with path.open("r", encoding="utf-8") as file:
            configured = json.load(file)
    except FileNotFoundError:
        return defaults
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(
            f"No se pudo cargar la configuración del proyecto: {error}"
        ) from error

    if not isinstance(configured, dict):
        raise ValueError("config.json debe contener un objeto JSON")

    result = defaults.copy()
    result.update(configured)
    configured_ingestion = configured.get("ingestion")
    configured_thresholds = configured.get("thresholds")
    result["ingestion"] = (
        {**defaults["ingestion"], **configured_ingestion}
        if isinstance(configured_ingestion, dict)
        else defaults["ingestion"].copy()
    )
    result["thresholds"] = (
        {**defaults["thresholds"], **configured_thresholds}
        if isinstance(configured_thresholds, dict)
        else defaults["thresholds"].copy()
    )
    return result
