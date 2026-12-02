"""Convert the raw CSV dataset into the application's JSON format."""

import csv
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from climegreen.config import CSV_PATH, JSON_PATH


def convert_dataset(
    csv_path: str | Path,
    json_path: str | Path,
    overwrite: bool = False,
) -> int:
    """Convert CSV rows to English-keyed JSON records and return the count."""
    records: list[dict[str, Any]] = []
    with Path(csv_path).open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            records.append(
                {
                    "date": row["fecha"],
                    "zone": row["zona"],
                    "temperature": float(row["temperatura_media_c"]),
                    "humidity": float(row["humedad_pct"]),
                    "wind": float(row["viento_kmh"]),
                    "rain": float(row["precipitacion_mm"]),
                }
            )

    output = Path(json_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and not overwrite:
        raise FileExistsError(f"Output file already exists: {output}")
    output.write_text(
        json.dumps(records, indent=4, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return len(records)


if __name__ == "__main__":
    total = convert_dataset(CSV_PATH, JSON_PATH, overwrite=True)
    print(f"Converted records: {total}")
    print(f"JSON generated at: {JSON_PATH}")
