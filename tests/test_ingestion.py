"""Tests for automatic Open-Meteo ingestion."""

import json

import climegreen.ingestion as ingestion
from climegreen.api_client import ApiError


def test_normalize_ingestion_rows_creates_one_record_per_zone():
    rows = [
        {
            "zone": "Centro",
            "temperature": 20,
            "humidity": 50,
            "wind_speed": 10,
            "rain": 0,
            "time": "2026-12-22T12:00",
        },
        {
            "zone": "Centro",
            "temperature": 22,
            "humidity": 54,
            "wind_speed": 14,
            "rain": 2,
            "time": "2026-12-22T12:00",
        },
    ]

    records = ingestion.normalize_ingestion_rows(rows)

    assert len(records) == 1
    assert records[0] == {
        "zone": "Centro",
        "temperature": 21.0,
        "humidity": 52.0,
        "wind": 12.0,
        "rain": 1.0,
        "source": "open-meteo",
        "date": "22/12/2026",
        "observed_at": "2026-12-22T12:00",
    }


def test_ingest_current_weather_preserves_manual_records(monkeypatch, tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "date": "22/12/2026",
                    "zone": "Centro",
                    "temperature": 18,
                    "humidity": 60,
                    "wind": 9,
                    "rain": 0,
                }
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        ingestion,
        "get_configured_territories",
        lambda: (),
    )
    monkeypatch.setattr(
        ingestion,
        "fetch_current_forecasts",
        lambda _client, territories: [
            {
                "zone": "Centro",
                "temperature": 21,
                "humidity": 52,
                "wind_speed": 12,
                "rain": 1,
                "time": "2026-12-22T12:00",
            }
        ],
    )
    result = ingestion.ingest_current_weather(
        json_path=json_path,
        config_path=tmp_path / "missing-config.json",
    )
    saved = json.loads(json_path.read_text(encoding="utf-8"))

    assert result["inserted"] == 1
    assert len(saved) == 2
    assert sum(record.get("source") == "open-meteo" for record in saved) == 1


def test_ingest_current_weather_returns_local_cache_on_api_failure(
    monkeypatch,
    tmp_path,
):
    json_path = tmp_path / "datos.json"
    cached = {
        "date": "22/12/2026",
        "zone": "Centro",
        "temperature": 21,
        "humidity": 52,
        "wind": 12,
        "rain": 1,
        "source": "open-meteo",
    }
    json_path.write_text(json.dumps([cached]), encoding="utf-8")
    monkeypatch.setattr(
        ingestion,
        "get_configured_territories",
        lambda: (),
    )
    monkeypatch.setattr(
        ingestion,
        "fetch_current_forecasts",
        lambda _client, territories: (_ for _ in ()).throw(
            ApiError("Servicio temporalmente no disponible")
        ),
    )

    result = ingestion.ingest_current_weather(
        json_path=json_path,
        config_path=tmp_path / "missing-config.json",
    )

    assert result["status"] == "cache"
    assert result["records"] == [cached]
    assert "no disponible" in result["error"]
