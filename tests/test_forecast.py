from __future__ import annotations

from climegreen.forecast import fetch_current_forecasts
from climegreen.territories import SPANISH_TERRITORIES


class FakeApiClient:
    def get_weather(self, endpoint, params):
        assert endpoint == "forecast"
        assert params["timezone"] == "Europe/Madrid"
        assert len(params["latitude"].split(",")) == len(SPANISH_TERRITORIES)
        return [
            {
                "current": {
                    "time": "2026-12-22T12:00",
                    "temperature_2m": 10,
                    "apparent_temperature": 9,
                    "relative_humidity_2m": 60,
                    "precipitation": 0,
                    "rain": 0,
                    "weather_code": 0,
                    "wind_speed_10m": 12,
                },
                "current_units": {
                    "temperature_2m": "°C",
                    "apparent_temperature": "°C",
                    "relative_humidity_2m": "%",
                    "precipitation": "mm",
                    "rain": "mm",
                    "weather_code": "wmo code",
                    "wind_speed_10m": "km/h",
                },
            }
            for _ in SPANISH_TERRITORIES
        ]


def test_fetch_current_forecasts_maps_all_territories():
    rows = fetch_current_forecasts(FakeApiClient())

    assert len(rows) == 52
    assert rows[0]["territory"] == "A Coruña"
    assert rows[0]["zone"] == "Norte"
    assert rows[0]["condition"] == "Despejado"
    assert rows[-1]["territory"] == "Zaragoza"
