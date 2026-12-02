"""Unit tests for input validation."""

from climegreen.validations import (
    validate_date,
    validate_humidity,
    validate_rain,
    validate_temperature,
    validate_wind,
    validate_zone,
)


def test_invalid_dates():
    assert validate_date("31/02/2026") is False
    assert validate_date("2026-02-01") is False
    assert validate_date("01/01/2999") is False
    assert validate_date("") is False


def test_valid_date():
    assert validate_date("15/03/2025") is True


def test_humidity_range():
    assert validate_humidity(110) is False
    assert validate_humidity(-1) is False
    assert validate_humidity(55) is True


def test_temperature_range():
    assert validate_temperature(80) is False
    assert validate_temperature(-20) is True
    assert validate_temperature(50) is True


def test_non_numeric_values():
    assert validate_temperature("abc") is False
    assert validate_wind(None) is False
    assert validate_rain("") is False


def test_wind_and_rain_ranges():
    assert validate_wind(151) is False
    assert validate_wind(0) is True
    assert validate_rain(-0.1) is False
    assert validate_rain(0) is True


def test_zone_is_case_insensitive():
    zones = ["Centro", "Retiro"]
    assert validate_zone("retiro", zones) is True
    assert validate_zone("Mars", zones) is False
    assert validate_zone("", zones) is False
