"""Tests for the interactive console menu helpers."""

import climegreen.cli as cli


def test_ingest_external_weather_reports_cache(monkeypatch, capsys):
    monkeypatch.setattr(
        cli,
        "ingest_current_weather",
        lambda: {
            "status": "cache",
            "error": "Timeout en la solicitud",
            "records": [
                {
                    "date": "22/12/2026",
                    "zone": "Centro",
                    "temperature": 21,
                }
            ],
        },
    )

    cli.ingest_external_weather()
    output = capsys.readouterr().out

    assert "No fue posible actualizar la API" in output
    assert "22/12/2026 | Centro | 21 °C" in output
