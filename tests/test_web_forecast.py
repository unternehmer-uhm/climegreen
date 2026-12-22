from __future__ import annotations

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
