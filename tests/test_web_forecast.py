from __future__ import annotations

import json

from climegreen import web


def test_forecast_route_filters_by_zone(monkeypatch):
    monkeypatch.setattr(
        web,
        "fetch_current_forecasts",
        lambda: [
            {"territory": "A Coruña", "zone": "Norte"},
            {"territory": "Madrid", "zone": "Centro"},
        ],
    )
    client = web.app.test_client()

    response = client.get("/prevision?zone=Norte")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert '<td data-label="Territorio">A Coruña</td>' in html
    assert '<td data-label="Territorio">Madrid</td>' not in html


def test_measurements_route_uses_api_records(monkeypatch, tmp_path):
    monkeypatch.setattr(
        web,
        "fetch_measurement_records",
        lambda: [
            {
                "date": "21/12/2026",
                "zone": "Centro",
                "temperature": 11,
                "humidity": 61,
                "wind": 21,
                "rain": 2,
            },
            {
                "date": "20/12/2026",
                "zone": "Norte",
                "temperature": 10,
                "humidity": 60,
                "wind": 20,
                "rain": 1,
            },
        ],
    )
    json_path = tmp_path / "datos.json"
    json_path.write_text("[]", encoding="utf-8")
    client = web.create_app(json_path).test_client()

    response = client.get("/")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "21/12/2026" in html
    assert "20/12/2026" in html


def test_measurements_route_shows_eight_rows(monkeypatch):
    monkeypatch.setattr(
        web,
        "fetch_measurement_records",
        lambda: [
            {
                "date": "21/12/2026",
                "zone": zone,
                "temperature": 11,
                "humidity": 61,
                "wind": 21,
                "rain": 2,
            }
            for zone in ("Centro", "Norte", "Sur", "Este", "Oeste")
        ]
        + [
            {
                "date": "20/12/2026",
                "zone": zone,
                "temperature": 10,
                "humidity": 60,
                "wind": 20,
                "rain": 1,
            }
            for zone in ("Centro", "Norte", "Sur", "Este", "Oeste")
        ],
    )
    client = web.app.test_client()

    response = client.get("/")
    html = response.get_data(as_text=True)

    assert html.count('data-label="Fecha"') == 8
    assert "Página 1 de 2" in html


def test_measurement_error_appears_in_dialog(monkeypatch):
    monkeypatch.setattr(web, "fetch_measurement_records", lambda: [])
    client = web.app.test_client()

    response = client.post(
        "/",
        data={
            "date": "21/12/2026",
            "zone": "Centro",
            "temperature": "invalid",
            "humidity": "61",
            "wind": "21",
            "rain": "2",
        },
    )
    html = response.get_data(as_text=True)

    assert '<dialog class="error-dialog"' in html
    assert "Todos los campos numéricos deben contener números." in html
    assert "errorDialog.showModal()" in html


def test_measurement_alert_appears_in_dialog(monkeypatch):
    monkeypatch.setattr(web, "fetch_measurement_records", lambda: [])
    monkeypatch.setattr(web, "load_data", lambda _path: [])
    monkeypatch.setattr(web, "save_data", lambda _path, _data: None)
    client = web.app.test_client()

    response = client.post(
        "/",
        data={
            "date": "22/12/2026",
            "zone": "Centro",
            "temperature": "50",
            "humidity": "50",
            "wind": "20",
            "rain": "0",
        },
    )
    html = response.get_data(as_text=True)

    assert '<dialog class="warning-dialog"' in html
    assert "Registro guardado con alertas" in html
    assert "ALERTA ROJA POR CALOR EXTREMO" in html
    assert "warningDialog.showModal()" in html


def test_api_records_override_manual_and_manual_fallback_is_kept(
    monkeypatch,
    tmp_path,
):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "date": "21/12/2026",
                    "zone": "Centro",
                    "temperature": 12,
                    "humidity": 62,
                    "wind": 22,
                    "rain": 3,
                },
                {
                    "date": "22/12/2026",
                    "zone": "Norte",
                    "temperature": 10,
                    "humidity": 60,
                    "wind": 20,
                    "rain": 1,
                },
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        web,
        "fetch_measurement_records",
        lambda: [
            {
                "date": "21/12/2026",
                "zone": "Centro",
                "temperature": 11,
                "humidity": 61,
                "wind": 21,
                "rain": 2,
            }
        ],
    )
    client = web.create_app(json_path).test_client()

    response = client.get("/")
    html = response.get_data(as_text=True)

    assert '<td class="num" data-label="Temperatura">11</td>' in html
    assert '<td class="num" data-label="Temperatura">12</td>' not in html
    assert "22/12/2026" in html
    assert '<td class="num" data-label="Temperatura">10</td>' in html


def test_statistics_api_records_override_manual(monkeypatch, tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "date": "21/12/2026",
                    "zone": "Centro",
                    "temperature": 12,
                    "humidity": 62,
                    "wind": 22,
                    "rain": 3,
                },
                {
                    "date": "22/12/2026",
                    "zone": "Norte",
                    "temperature": 10,
                    "humidity": 60,
                    "wind": 20,
                    "rain": 1,
                },
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        web,
        "fetch_historical_records",
        lambda: [
            {
                "date": "21/12/2026",
                "zone": "Centro",
                "temperature": 11,
                "humidity": 61,
                "wind": 21,
                "rain": 2,
            }
        ],
    )
    client = web.create_app(json_path).test_client()

    response = client.get("/estadisticas")
    html = response.get_data(as_text=True)

    assert "21/12/2026" in html
    assert "22/12/2026" in html
    assert "11.00" in html
    assert '<td class="num" data-label="Temperatura media °C">12.00</td>' not in html
