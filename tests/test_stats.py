"""Unit tests for climate statistics."""

import pytest

from climegreen.stats import calculate_averages, print_averages

RECORDS = [
    {
        "date": "26/11/2025",
        "zone": "Centro",
        "temperature": 20,
        "humidity": 50,
        "wind": 10,
        "rain": 0,
    },
    {
        "date": "2025-11-26",
        "zone": "Norte",
        "temperature": 30,
        "humidity": 70,
        "wind": 20,
        "rain": 4,
    },
    {
        "date": "27/11/2025",
        "zone": "Sur",
        "temperature": 10,
        "humidity": 90,
        "wind": 5,
        "rain": 10,
    },
    {
        "date": "05/12/2025",
        "zone": "Centro",
        "temperature": 0,
        "humidity": 40,
        "wind": 0,
        "rain": 0,
    },
    {
        "date": "2024-01-01",
        "zone": "Oeste",
        "temperature": 8,
        "humidity": 60,
        "wind": 8,
        "rain": 2,
    },
]


def test_daily_averages_use_english_fields_and_both_date_formats() -> None:
    averages = calculate_averages(RECORDS, "daily")

    assert averages["2025-11-26"] == {
        "temperature": 25.0,
        "humidity": 60.0,
        "wind": 15.0,
        "rain": 2.0,
        "count": 2,
    }


def test_weekly_averages_group_dates_in_the_same_iso_week() -> None:
    averages = calculate_averages(RECORDS, "weekly")

    assert averages["2025-W48"]["temperature"] == 20.0
    assert averages["2025-W48"]["count"] == 3


def test_monthly_and_yearly_averages() -> None:
    monthly = calculate_averages(RECORDS, "monthly")
    yearly = calculate_averages(RECORDS, "yearly")

    assert monthly["2025-11"]["temperature"] == 20.0
    assert monthly["2025-12"]["temperature"] == 0.0
    assert yearly["2025"]["count"] == 4
    assert yearly["2024"]["temperature"] == 8.0


def test_zone_filter_is_case_insensitive() -> None:
    averages = calculate_averages(RECORDS, "monthly", zone="norte")

    assert list(averages) == ["2025-11"]
    assert averages["2025-11"]["temperature"] == 30.0
    assert averages["2025-11"]["count"] == 1


def test_records_that_fail_validation_are_excluded() -> None:
    invalid_records = [
        {
            **RECORDS[0],
            "date": "31/02/2025",
        },
        {
            **RECORDS[0],
            "temperature": 51,
        },
        {
            **RECORDS[0],
            "rain": "not a number",
        },
        {
            **RECORDS[0],
            "zone": "Unknown",
        },
        None,
    ]

    averages = calculate_averages([*RECORDS, *invalid_records], "daily")

    assert averages["2025-11-26"]["count"] == 2
    assert "2025-02-31" not in averages


def test_empty_records_and_invalid_period() -> None:
    assert calculate_averages([], "daily") == {}
    with pytest.raises(ValueError, match="Invalid period"):
        calculate_averages(RECORDS, "biweekly")


def test_print_averages_outputs_headers_and_empty_message(capsys) -> None:
    print_averages(calculate_averages(RECORDS[:1], "daily"))
    assert "Period" in capsys.readouterr().out

    print_averages({})
    assert "There is no data" in capsys.readouterr().out
