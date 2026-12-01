
import csv
import sys
from pathlib import Path

# Garantiza que el paquete climegreen sea importable al ejecutar el script
# directamente desde la carpeta scripts/.
RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from climegreen.core.almacenamiento import escribir_json  # noqa: E402

RUTA_CSV = RAIZ / "data/raw/datos_meteorologicos_prueba.csv"
RUTA_JSON = RAIZ / "data/datos.json"


def convertir_dataset(ruta_csv, ruta_json):
    """Convierte el CSV meteorológico al JSON de ClimeGreen."""

    datos = []

    with open(ruta_csv, "r", encoding="utf-8-sig") as archivo:
        lector = csv.DictReader(archivo)

        for fila in lector:
            registro = {
                "fecha": fila["fecha"],
                "zona": fila["zona"],
                "temperatura": float(fila["temperatura_media_c"]),
                "humedad": float(fila["humedad_pct"]),
                "viento": float(fila["viento_kmh"]),
                "lluvia": float(fila["precipitacion_mm"])
            }

            datos.append(registro)

    # Serialización centralizada en el módulo de almacenamiento (sin duplicar
    # el bloque json.dump). Si el destino ya existe, se escribe como .new
    # para no pisar datos existentes.
    destino = Path(ruta_json)
    if destino.exists():
        destino = destino.with_name(f"{destino.stem}.new{destino.suffix}")
    escribir_json(destino, datos)

    print(f"Registros convertidos: {len(datos)}")
    print(f"JSON generado en: {destino}")


if __name__ == "__main__":
    convertir_dataset(RUTA_CSV, RUTA_JSON)
