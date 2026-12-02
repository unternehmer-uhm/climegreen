"""Unit tests for climate alerts."""

import pytest

from climegreen.alerts import evaluate_alerts, evaluate_record, format_alert_block


def test_no_alerts_in_normal_conditions() -> None:
    assert evaluate_alerts(24.0, 18.5, 0.0) == []


def test_exact_thresholds_activate_alerts() -> None:
    assert evaluate_alerts(35.0, 0.0, 0.0) == [
        "ALERTA AMARILLA POR CALOR (35.0 °C >= 35 °C)"
    ]
    assert evaluate_alerts(40.0, 0.0, 0.0) == [
        "ALERTA ROJA POR CALOR EXTREMO (40.0 °C >= 40 °C)"
    ]
    assert evaluate_alerts(0.0, 50.0, 0.0) == [
        "ALERTA NARANJA POR VIENTO (50.0 km/h >= 50 km/h)"
    ]
    assert evaluate_alerts(0.0, 70.0, 0.0) == [
        "ALERTA ROJA POR VIENTO FUERTE (70.0 km/h >= 70 km/h)"
    ]
    assert evaluate_alerts(0.0, 0.0, 15.0) == [
        "ALERTA AMARILLA POR LLUVIA INTENSA (15.0 mm >= 15 mm)"
    ]
    assert evaluate_alerts(0.0, 0.0, 40.0) == [
        "ALERTA ROJA POR LLUVIA TORRENCIAL (40.0 mm >= 40 mm)"
    ]


def test_red_level_excludes_lower_level_for_same_variable() -> None:
    result = evaluate_alerts(42.5, 75.0, 45.0)
    assert len(result) == 3
    assert result[0] == "ALERTA ROJA POR CALOR EXTREMO (42.5 °C >= 40 °C)"
    assert result[1] == "ALERTA ROJA POR VIENTO FUERTE (75.0 km/h >= 70 km/h)"
    assert result[2] == "ALERTA ROJA POR LLUVIA TORRENCIAL (45.0 mm >= 40 mm)"


def test_simultaneous_alerts_for_multiple_variables() -> None:
    assert evaluate_alerts(36.0, 55.0, 20.0) == [
        "ALERTA AMARILLA POR CALOR (36.0 °C >= 35 °C)",
        "ALERTA NARANJA POR VIENTO (55.0 km/h >= 50 km/h)",
        "ALERTA AMARILLA POR LLUVIA INTENSA (20.0 mm >= 15 mm)",
    ]


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        (
            {
                "date": "15/07/2025",
                "zone": "Centro",
                "temperature": 41.2,
                "humidity": 25.0,
                "wind": 52.0,
                "rain": 0.0,
            },
            [
                "ALERTA ROJA POR CALOR EXTREMO (41.2 °C >= 40 °C)",
                "ALERTA NARANJA POR VIENTO (52.0 km/h >= 50 km/h)",
            ],
        ),
        (
            {
                "date": "28/11/2025",
                "zone": "Norte",
                "temperature": "14.5",
                "wind": "12",
                "rain": "0",
            },
            [],
        ),
    ],
)
def test_evaluate_record(record: dict, expected: list[str]) -> None:
    assert evaluate_record(record) == expected


def test_format_alert_block_with_and_without_alerts() -> None:
    assert (
        format_alert_block([], zone="Centro") == "Sin alertas meteorológicas activadas."
    )
    output = format_alert_block(["ALERTA NARANJA POR VIENTO"], zone="Centro")
    assert "Protocolos activados en Centro:" in output
    assert "ALERTA NARANJA POR VIENTO" in output
