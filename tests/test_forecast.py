from __future__ import annotations

from datetime import date

from climegreen.forecast import (
    fetch_current_forecasts,
    fetch_historical_records,
    fetch_measurement_records,
    historical_date_range,
    measurement_date_range,
)
from climegreen.territories import (
    SPANISH_TERRITORIES,
    get_configured_territories,
    save_zone_assignments,
)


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
    assert rows[0]["display_time"] == "22/12/2026 12:00"
    assert rows[-1]["territory"] == "Zaragoza"


def test_measurement_date_range_ends_yesterday():
    assert measurement_date_range(date(2026, 12, 22)) == (
        "2026-12-20",
        "2026-12-21",
    )


def test_fetch_measurement_records_preserves_territory():
    class DailyApiClient:
        def get_weather(self, endpoint, params):
            assert endpoint == "forecast"
            assert params["start_date"] == "2026-12-20"
            assert params["end_date"] == "2026-12-21"
            return [
                {
                    "daily": {
                        "time": ["2026-12-20", "2026-12-21"],
                        "temperature_2m_mean": [10, 11],
                        "relative_humidity_2m_mean": [60, 61],
                        "wind_speed_10m_max": [20, 21],
                        "precipitation_sum": [1, 2],
                    }
                }
                for _ in SPANISH_TERRITORIES
            ]

    records = fetch_measurement_records(
        DailyApiClient(),
        today=date(2026, 12, 22),
    )

    assert len(records) == 104
    assert records[0]["date"] == "21/12/2026"
    assert records[0]["zone"] == "Norte"
    assert records[0]["region"] == "A Coruña"
    assert records[0]["source"] == "open-meteo"
    assert "observed_at" not in records[0]
    assert records[0]["temperature"] == 11
    assert records[-1]["date"] == "20/12/2026"
    assert records[-1]["zone"] == "Centro"


def test_historical_date_range_ends_yesterday():
    assert historical_date_range(date(2026, 12, 22)) == (
        "2026-09-23",
        "2026-12-21",
    )


def test_fetch_historical_records_preserves_territories():
    class HistoricalApiClient:
        def get_weather(self, endpoint, params):
            assert endpoint == (
                "https://archive-api.open-meteo.com/v1/archive"
            )
            assert params["start_date"] == "2026-09-23"
            assert params["end_date"] == "2026-12-21"
            return [
                {
                    "daily": {
                        "time": ["2026-12-21"],
                        "temperature_2m_mean": [10],
                        "relative_humidity_2m_mean": [60],
                        "wind_speed_10m_max": [20],
                        "precipitation_sum": [1],
                    }
                }
                for _ in SPANISH_TERRITORIES
            ]

    rows = fetch_historical_records(
        HistoricalApiClient(),
        today=date(2026, 12, 22),
    )

    assert len(rows) == 52
    assert rows[0]["date"] == "21/12/2026"
    assert rows[0]["zone"] == "Norte"
    assert rows[0]["region"] == "A Coruña"
    assert rows[0]["source"] == "open-meteo"
    assert rows[0]["temperature"] == 10


def test_configured_territories_use_saved_zone(tmp_path):
    config_path = tmp_path / "territory_zones.json"
    assignments = {
        territory.name: territory.zone for territory in SPANISH_TERRITORIES
    }
    assignments["Madrid"] = "Norte"
    save_zone_assignments(assignments, config_path)

    territories = get_configured_territories(config_path)
    madrid = next(
        territory for territory in territories if territory.name == "Madrid"
    )
    assert madrid.zone == "Norte"
