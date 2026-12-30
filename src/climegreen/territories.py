"""Spanish territories and their geographic zone assignments."""

from __future__ import annotations

import json
import logging
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import TERRITORY_CONFIG_PATH, VALID_ZONES


@dataclass(frozen=True)
class Territory:
    """A Spanish province or autonomous city with API coordinates."""

    name: str
    zone: str
    latitude: float
    longitude: float


SPANISH_TERRITORIES = (
    Territory("A Coruña", "Norte", 43.3623, -8.4115),
    Territory("Álava", "Norte", 42.8467, -2.6725),
    Territory("Albacete", "Centro", 38.9942, -1.8564),
    Territory("Alicante", "Este", 38.3452, -0.4810),
    Territory("Almería", "Sur", 36.8402, -2.4679),
    Territory("Asturias", "Norte", 43.3603, -5.8448),
    Territory("Ávila", "Centro", 40.6565, -4.7000),
    Territory("Badajoz", "Oeste", 38.8794, -6.9706),
    Territory("Baleares", "Este", 39.5696, 2.6502),
    Territory("Barcelona", "Este", 41.3851, 2.1734),
    Territory("Burgos", "Norte", 42.3409, -3.6997),
    Territory("Cáceres", "Oeste", 39.4745, -6.3717),
    Territory("Cádiz", "Sur", 36.5298, -6.2926),
    Territory("Cantabria", "Norte", 43.4623, -3.8099),
    Territory("Castellón", "Este", 39.9864, -0.0513),
    Territory("Ceuta", "Sur", 35.8894, -5.3214),
    Territory("Ciudad Real", "Centro", 38.9863, -3.9290),
    Territory("Córdoba", "Sur", 37.8882, -4.7794),
    Territory("Cuenca", "Centro", 40.0704, -2.1374),
    Territory("Girona", "Este", 41.9794, 2.8214),
    Territory("Granada", "Sur", 37.1773, -3.5986),
    Territory("Guadalajara", "Centro", 40.6325, -3.1629),
    Territory("Gipuzkoa", "Norte", 43.3183, -1.9812),
    Territory("Huelva", "Sur", 37.2614, -6.9447),
    Territory("Huesca", "Centro", 42.1362, -0.4087),
    Territory("Jaén", "Sur", 37.7796, -3.7849),
    Territory("La Rioja", "Norte", 42.4668, -2.4490),
    Territory("Las Palmas", "Sur", 28.1235, -15.4366),
    Territory("León", "Norte", 42.5987, -5.5671),
    Territory("Lleida", "Este", 41.6176, 0.6200),
    Territory("Lugo", "Norte", 43.0099, -7.5560),
    Territory("Madrid", "Centro", 40.4168, -3.7038),
    Territory("Málaga", "Sur", 36.7213, -4.4214),
    Territory("Melilla", "Sur", 35.2923, -2.9381),
    Territory("Murcia", "Este", 37.9922, -1.1307),
    Territory("Navarra", "Norte", 42.8125, -1.6458),
    Territory("Ourense", "Norte", 42.3400, -7.8641),
    Territory("Palencia", "Norte", 42.0097, -4.5278),
    Territory("Pontevedra", "Norte", 42.4300, -8.6444),
    Territory("Salamanca", "Oeste", 40.9701, -5.6635),
    Territory("Santa Cruz de Tenerife", "Sur", 28.4682, -16.2546),
    Territory("Segovia", "Centro", 40.9429, -4.1088),
    Territory("Sevilla", "Sur", 37.3891, -5.9845),
    Territory("Soria", "Centro", 41.7666, -2.4790),
    Territory("Tarragona", "Este", 41.1189, 1.2445),
    Territory("Teruel", "Centro", 40.3440, -1.1065),
    Territory("Toledo", "Centro", 39.8628, -4.0273),
    Territory("Valencia", "Este", 39.4699, -0.3763),
    Territory("Valladolid", "Centro", 41.6523, -4.7245),
    Territory("Vizcaya", "Norte", 43.2630, -2.9350),
    Territory("Zamora", "Oeste", 41.5034, -5.7447),
    Territory("Zaragoza", "Centro", 41.6488, -0.8891),
)

TERRITORY_NAMES = tuple(territory.name for territory in SPANISH_TERRITORIES)
logger = logging.getLogger(__name__)


class TerritoryConfigurationError(RuntimeError):
    """Raised when a territory zone configuration is invalid."""


def load_zone_assignments(
    config_path: str | Path = TERRITORY_CONFIG_PATH,
) -> dict[str, str]:
    """Load saved territory zones, falling back to the default assignments."""
    defaults = {territory.name: territory.zone for territory in SPANISH_TERRITORIES}
    path = Path(config_path)
    try:
        with path.open("r", encoding="utf-8") as file:
            data: Any = json.load(file)
    except FileNotFoundError:
        return defaults
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as error:
        logger.warning(
            "No se pudo cargar la configuración de territorios",
            extra={
                "context": {
                    "config_path": str(path),
                    "error": str(error),
                }
            },
        )
        raise TerritoryConfigurationError(
            f"No se pudo leer la configuración de territorios: {error}"
        ) from error

    if not isinstance(data, dict):
        logger.warning(
            "Configuración de territorios con formato inválido",
            extra={"context": {"config_path": str(path)}},
        )
        raise TerritoryConfigurationError(
            "La configuración de territorios debe ser un objeto JSON"
        )
    if set(data) != set(defaults):
        logger.warning(
            "Configuración de territorios incompleta",
            extra={
                "context": {
                    "config_path": str(path),
                    "configured": len(data),
                    "required": len(defaults),
                }
            },
        )
        raise TerritoryConfigurationError(
            "La configuración de territorios no contiene todos los territorios"
        )

    assignments = {}
    valid_zones = set(VALID_ZONES)
    for name, zone in data.items():
        if zone not in valid_zones:
            logger.warning(
                "Zona inválida en la configuración de territorios",
                extra={
                    "context": {
                        "config_path": str(path),
                        "territory": name,
                        "zone": zone,
                    }
                },
            )
            raise TerritoryConfigurationError(
                f"La zona '{zone}' no es válida para {name}"
            )
        assignments[name] = zone
    return assignments


def save_zone_assignments(
    assignments: dict[str, str],
    config_path: str | Path = TERRITORY_CONFIG_PATH,
) -> None:
    """Persist territory zone assignments atomically."""
    defaults = {territory.name: territory.zone for territory in SPANISH_TERRITORIES}
    if set(assignments) != set(defaults):
        raise TerritoryConfigurationError(
            "La configuración debe contener todos los territorios"
        )
    valid_zones = set(VALID_ZONES)
    if any(zone not in valid_zones for zone in assignments.values()):
        raise TerritoryConfigurationError("La configuración contiene una zona inválida")

    path = Path(config_path)
    temporary: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            delete=False,
        ) as file:
            temporary = Path(file.name)
            json.dump(assignments, file, indent=4, ensure_ascii=False)
            file.write("\n")
        if path.exists():
            shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
        temporary.replace(path)
        logger.info(
            "Configuración de territorios guardada",
            extra={
                "context": {
                    "config_path": str(path),
                    "territories": len(assignments),
                }
            },
        )
    except OSError as error:
        logger.exception(
            "No se pudo guardar la configuración de territorios",
            extra={
                "context": {
                    "config_path": str(path),
                    "error": str(error),
                }
            },
        )
        raise TerritoryConfigurationError(
            f"No se pudo guardar la configuración de territorios: {error}"
        ) from error
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def get_configured_territories(
    config_path: str | Path = TERRITORY_CONFIG_PATH,
) -> tuple[Territory, ...]:
    """Return territories with their persisted zone assignments."""
    assignments = load_zone_assignments(config_path)
    return tuple(
        Territory(
            name=territory.name,
            zone=assignments[territory.name],
            latitude=territory.latitude,
            longitude=territory.longitude,
        )
        for territory in SPANISH_TERRITORIES
    )
