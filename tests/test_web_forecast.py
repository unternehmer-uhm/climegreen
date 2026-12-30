from __future__ import annotations

import json

from climegreen import web


def test_forecast_route_filters_by_zone(tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "date": "23/12/2026",
                    "zone": "Norte",
                    "region": "A Coruña",
                    "source": "open-meteo",
                    "observed_at": "2026-12-23T12:00",
                    "temperature": 10,
                    "humidity": 60,
                    "wind": 20,
                    "rain": 0,
                },
                {
                    "date": "23/12/2026",
                    "zone": "Centro",
                    "region": "Madrid",
                    "source": "open-meteo",
                    "observed_at": "2026-12-23T12:00",
                    "temperature": 11,
                    "humidity": 61,
                    "wind": 21,
                    "rain": 1,
                },
            ]
        ),
        encoding="utf-8",
    )
    client = web.create_app(json_path).test_client()

    response = client.get("/prevision?zone=Norte")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert '<td data-label="Territorio">A Coruña</td>' in html
    assert '<td data-label="Territorio">Madrid</td>' not in html
    assert '<td class="mono" data-label="Hora">23/12/2026 12:00</td>' in html


def test_measurements_route_reads_persisted_api_records(tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
            {
                "date": "21/12/2026",
                "zone": "Centro",
                "region": "Madrid",
                "source": "open-meteo",
                "temperature": 11,
                "humidity": 61,
                "wind": 21,
                "rain": 2,
            },
            {
                "date": "20/12/2026",
                "zone": "Norte",
                "region": "A Coruña",
                "source": "open-meteo",
                "temperature": 10,
                "humidity": 60,
                "wind": 20,
                "rain": 1,
            },
            ],
        ),
        encoding="utf-8",
    )
    client = web.create_app(json_path).test_client()

    response = client.get("/")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "21/12/2026" in html
    assert "20/12/2026" in html
    assert "21/12/2026 00:00" not in html
    assert "20/12/2026 00:00" not in html
    assert "Centro (Madrid)" in html
    assert "Norte (A Coruña)" in html
    assert "API (open-meteo)" in html
    assert "REGISTRO DE MEDICIONES" in html
    assert "Fuente / Origen" in html
    assert "Temperatura °C" in html
    assert "Humedad %" in html
    assert "Viento km/h" in html
    assert "Lluvia mm" in html


def test_measurements_route_shows_eight_rows(tmp_path):
    records = [
        {
            "date": "21/12/2026",
            "zone": zone,
            "region": zone,
            "source": "open-meteo",
            "temperature": 11,
            "humidity": 61,
            "wind": 21,
            "rain": 2,
        }
        for zone in ("Centro", "Norte", "Sur", "Este", "Oeste")
    ] + [
        {
            "date": "20/12/2026",
            "zone": zone,
            "region": zone,
            "source": "open-meteo",
            "temperature": 10,
            "humidity": 60,
            "wind": 20,
            "rain": 1,
        }
        for zone in ("Centro", "Norte", "Sur", "Este", "Oeste")
    ]
    json_path = tmp_path / "datos.json"
    json_path.write_text(json.dumps(records), encoding="utf-8")
    client = web.create_app(json_path).test_client()

    response = client.get("/")
    html = response.get_data(as_text=True)

    assert html.count('data-label="Fecha"') == 8
    assert "Página 1 de 2" in html


def test_measurement_error_appears_in_dialog(monkeypatch):
    monkeypatch.setattr(
        web,
        "fetch_measurement_records",
        lambda **_kwargs: [],
    )
    client = web.app.test_client()

    response = client.post(
        "/",
        data={
            "date": "21/12/2026",
            "zone": "Centro",
            "region": "Madrid",
            "region": "Madrid",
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


def test_measurement_requires_region(monkeypatch):
    monkeypatch.setattr(
        web,
        "fetch_measurement_records",
        lambda **_kwargs: [],
    )
    client = web.app.test_client()

    response = client.post(
        "/",
        data={
            "date": "21/12/2026",
            "zone": "Centro",
            "temperature": "11",
            "humidity": "61",
            "wind": "21",
            "rain": "2",
        },
    )
    html = response.get_data(as_text=True)

    assert "La región no puede estar vacía." in html


def test_measurement_alert_appears_in_dialog(monkeypatch):
    monkeypatch.setattr(
        web,
        "fetch_measurement_records",
        lambda **_kwargs: [],
    )
    monkeypatch.setattr(web, "load_data", lambda _path: [])
    monkeypatch.setattr(web, "save_data", lambda _path, _data: None)
    client = web.app.test_client()

    response = client.post(
        "/",
        data={
            "date": "22/12/2026",
            "zone": "Centro",
            "region": "Madrid",
            "region": "Madrid",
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
    assert 'value="22/12/2026"' not in html
    assert 'value="50"' not in html


def test_measurement_form_has_calendar_and_filtered_regions(tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text("[]", encoding="utf-8")
    client = web.create_app(json_path).test_client()

    html = client.get("/").get_data(as_text=True)

    assert html.count('type="date"') == 3
    assert 'id="measurement-region"' in html
    assert 'const regionOptions =' in html
    assert "Madrid" in html
    assert "A Coru" in html
    filter_start = html.index('<form method="get" class="filters">')
    filter_end = html.index('<div class="table-wrap">')
    assert "Exportar CSV" not in html[filter_start:filter_end]


def test_manual_old_date_is_displayed_without_today_time(tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "date": "01/01/2025",
                    "zone": "Centro",
                    "region": "Madrid",
                    "temperature": 10,
                    "humidity": 60,
                    "wind": 20,
                    "rain": 0,
                    "source": "manual",
                    "observed_at": "2026-12-24T01:00",
                }
            ]
        ),
        encoding="utf-8",
    )

    html = web.create_app(json_path).test_client().get("/").get_data(
        as_text=True
    )

    assert "01/01/2025 01:00" in html
    assert "24/12/2026" not in html


def test_manual_form_keeps_registered_old_date(tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text("[]", encoding="utf-8")
    client = web.create_app(json_path).test_client()

    response = client.post(
        "/",
        data={
            "date": "01/01/2025",
            "zone": "Centro",
            "region": "Madrid",
            "temperature": "10",
            "humidity": "60",
            "wind": "20",
            "rain": "0",
        },
    )
    html = response.get_data(as_text=True)
    saved = json.loads(json_path.read_text(encoding="utf-8"))

    assert response.status_code == 200
    assert saved[0]["date"] == "01/01/2025"
    assert saved[0]["observed_at"].startswith("20")
    assert "01/01/2025" in html
    assert "24/12/2026" not in html


def test_multiple_alerts_render_as_separate_badges(tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "date": "24/12/2026",
                    "zone": "Centro",
                    "region": "Madrid",
                    "temperature": 41,
                    "humidity": 50,
                    "wind": 75,
                    "rain": 45,
                    "source": "manual",
                    "observed_at": "2026-12-24T01:00",
                }
            ]
        ),
        encoding="utf-8",
    )

    html = web.create_app(json_path).test_client().get("/").get_data(
        as_text=True
    )

    assert html.count('class="alert-line alert-red"') == 3
    assert html.count('class="pill pill-yellow"') == 0


def test_api_and_manual_records_are_kept_separate(tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "date": "21/12/2026",
                    "zone": "Centro",
                    "region": "Madrid",
                    "source": "open-meteo",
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
    client = web.create_app(json_path).test_client()

    response = client.get("/")
    html = response.get_data(as_text=True)

    assert '<td class="num" data-label="Temperatura">12</td>' in html
    assert '<td class="num" data-label="Temperatura">12</td>' in html
    assert "22/12/2026" in html
    assert '<td class="num" data-label="Temperatura">10</td>' in html
    assert "Manual*" in html
    assert "API (open-meteo)" in html


def test_automatic_ingestion_button_and_route(monkeypatch, tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text("[]", encoding="utf-8")
    captured = {}

    def fake_ingestion(**kwargs):
        captured.update(kwargs)
        return {
            "status": "updated",
            "inserted": 52,
            "updated": 0,
            "unchanged": 0,
        }

    monkeypatch.setattr(web, "ingest_current_weather", fake_ingestion)
    monkeypatch.setattr(
        web,
        "fetch_current_forecasts",
        lambda **_kwargs: [],
    )
    client = web.create_app(json_path).test_client()

    page = client.get("/prevision")
    assert "Ingesta automática" in page.get_data(as_text=True)

    response = client.post("/ingesta-automatica", follow_redirects=True)
    html = response.get_data(as_text=True)

    assert captured["json_path"] == json_path
    assert "Ingesta automática completada" in html
    assert "52 insertados" in html
    assert "Última ingesta " in html


def test_automatic_ingestion_uses_cache_without_live_forecast(
    monkeypatch,
    tmp_path,
):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "date": "23/12/2026",
                    "zone": "Centro",
                    "region": "Madrid",
                    "temperature": 10,
                    "humidity": 60,
                    "wind": 20,
                    "rain": 0,
                    "source": "open-meteo",
                    "observed_at": "2026-12-23T17:45",
                }
            ]
        ),
        encoding="utf-8",
    )

    def fail_live_forecast(*_args, **_kwargs):
        raise AssertionError("La redirección no debe volver a consultar API")

    monkeypatch.setattr(web, "fetch_current_forecasts", fail_live_forecast)
    monkeypatch.setattr(
        web,
        "ingest_current_weather",
        lambda **_kwargs: {
            "status": "cache",
            "error": "Daily API request limit exceeded",
        },
    )
    client = web.create_app(json_path).test_client()

    response = client.post("/ingesta-automatica", follow_redirects=True)
    html = response.get_data(as_text=True)

    assert "API temporalmente limitada" in html
    assert "Caché local" in html
    assert "Madrid" in html


def test_index_header_shows_latest_persisted_ingest(tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "date": "23/12/2026",
                    "zone": "Centro",
                    "region": "Madrid",
                    "temperature": 10,
                    "humidity": 60,
                    "wind": 20,
                    "rain": 0,
                    "source": "open-meteo",
                    "observed_at": "2026-12-23T17:45",
                }
            ]
        ),
        encoding="utf-8",
    )

    client = web.create_app(json_path).test_client()
    html = client.get("/").get_data(as_text=True)

    assert "Última ingesta 23/12/26 17:45" in html


def test_statistics_reads_persisted_cache_without_api(monkeypatch, tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(
        json.dumps(
            [
                {
                    "date": "21/12/2026",
                    "zone": "Centro",
                    "region": "Madrid",
                    "temperature": 12,
                    "humidity": 62,
                    "wind": 22,
                    "rain": 3,
                    "source": "manual",
                },
                {
                    "date": "22/12/2026",
                    "zone": "Norte",
                    "region": "A Coruña",
                    "temperature": 10,
                    "humidity": 60,
                    "wind": 20,
                    "rain": 1,
                    "source": "manual",
                },
                {
                    "date": "21/12/2026",
                    "zone": "Centro",
                    "region": "Madrid",
                    "temperature": 11,
                    "humidity": 61,
                    "wind": 21,
                    "rain": 2,
                    "source": "open-meteo",
                },
            ]
        ),
        encoding="utf-8",
    )
    def fail_api(*_args, **_kwargs):
        raise AssertionError("La página no debe consultar la API histórica")

    monkeypatch.setattr(
        web,
        "fetch_historical_records",
        fail_api,
        raising=False,
    )
    client = web.create_app(json_path).test_client()

    response = client.get("/estadisticas")
    html = response.get_data(as_text=True)

    assert "21/12/2026" in html
    assert "22/12/2026" in html
    assert "11.00" in html
    assert '<td class="num" data-label="Temperatura media °C">12.00</td>' not in html


def test_configuration_moves_territory_and_recalculates(monkeypatch, tmp_path):
    config_path = tmp_path / "territory_zones.json"
    json_path = tmp_path / "datos.json"
    json_path.write_text("[]", encoding="utf-8")
    client = web.create_app(json_path, config_path).test_client()

    response = client.post(
        "/configuracion",
        data={"territory": "Madrid", "zone": "Norte"},
    )
    assert response.status_code == 200
    assert "Madrid se movió a la zona Norte." in response.get_data(
        as_text=True
    )

    captured = {}

    def fake_forecast(**kwargs):
        captured["territories"] = kwargs["territories"]
        return []

    client.get("/prevision")

    from climegreen.territories import get_configured_territories

    madrid = next(
        territory
        for territory in get_configured_territories(config_path)
        if territory.name == "Madrid"
    )
    assert madrid.zone == "Norte"
