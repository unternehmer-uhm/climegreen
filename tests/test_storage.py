"""Unit tests for JSON persistence."""

import json

import pytest

from climegreen.storage import (
    add_record,
    filter_by_zone,
    load_data,
    record_identity,
    save_data,
)

RECORD_CENTRE = {
    "date": "2025-01-01",
    "zone": "Centro",
    "temperature": 15.0,
    "humidity": 65.0,
    "wind": 12.0,
    "rain": 0.0,
}
RECORD_NORTH = {
    "date": "2025-01-01",
    "zone": "Norte",
    "temperature": 12.0,
    "humidity": 70.0,
    "wind": 18.0,
    "rain": 2.0,
}


def test_load_data(tmp_path):
    path = tmp_path / "data.json"
    path.write_text(json.dumps([RECORD_CENTRE]), encoding="utf-8")
    loaded = load_data(path)
    assert loaded[0]["record_key"] == "2025-01-01|centro|manual"


def test_load_missing_file(tmp_path):
    assert load_data(tmp_path / "missing.json") == []


def test_load_corrupt_json(tmp_path):
    path = tmp_path / "data.json"
    path.write_text("invalid JSON", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        load_data(path)


def test_save_preserves_existing_records(tmp_path):
    path = tmp_path / "data.json"
    save_data(path, [RECORD_CENTRE])
    data = load_data(path)
    assert add_record(data, RECORD_NORTH)
    save_data(path, data)
    loaded = load_data(path)
    assert loaded[0]["record_key"] == "2025-01-01|centro|manual"
    assert loaded[1]["record_key"] == "2025-01-01|norte|manual"


def test_backup_is_created(tmp_path):
    path = tmp_path / "data.json"
    save_data(path, [RECORD_CENTRE])
    save_data(path, [RECORD_CENTRE, RECORD_NORTH])
    backup = load_data(tmp_path / "data.json.bak")
    assert backup[0]["record_key"] == "2025-01-01|centro|manual"


def test_duplicate_is_rejected():
    data = [RECORD_CENTRE.copy()]
    duplicate = RECORD_CENTRE.copy()
    duplicate["temperature"] = 20.0
    assert add_record(data, duplicate) is False
    assert data[0]["record_key"] == "2025-01-01|centro|manual"
    assert data[0]["temperature"] == 15.0


def test_same_date_different_zone_is_allowed():
    data = [RECORD_CENTRE.copy()]
    assert add_record(data, RECORD_NORTH.copy()) is True
    assert len(data) == 2


def test_manual_and_api_records_can_share_date_and_zone():
    manual = RECORD_CENTRE.copy()
    api = RECORD_CENTRE.copy()
    api["source"] = "open-meteo"
    data = [manual]

    assert add_record(data, api) is True
    assert len(data) == 2
    assert data[0]["record_key"] == "2025-01-01|centro|manual"
    assert data[1]["record_key"] == "2025-01-01|centro|open-meteo"


def test_identity_normalizes_date_case_and_accents():
    record = {
        "date": "01-01-2025",
        "zone": "  Centro ",
        "region": "Ávila",
        "source": "Open-Meteo",
    }

    assert record_identity(record) == (
        "2025-01-01|centro|avila|open-meteo"
    )


def test_same_identity_replaces_existing_record():
    from climegreen.storage import upsert_record

    original = {
        **RECORD_CENTRE,
        "region": "Ávila",
        "source": "open-meteo",
        "temperature": 15,
    }
    updated = {
        **original,
        "date": "2025-01-01",
        "zone": "centro",
        "region": "avila",
        "temperature": 21,
    }
    data = [original]

    assert upsert_record(data, updated) is True
    assert len(data) == 1
    assert data[0]["temperature"] == 21
    assert data[0]["record_key"] == (
        "2025-01-01|centro|avila|open-meteo"
    )


def test_api_record_is_replaced_when_reingested():
    from climegreen.storage import upsert_record

    original = RECORD_CENTRE.copy()
    original["source"] = "open-meteo"
    updated = original.copy()
    updated["temperature"] = 21.0
    data = [original]

    assert upsert_record(data, updated) is True
    assert data[0]["temperature"] == 21.0


def test_api_record_with_different_observed_at_is_preserved():
    from climegreen.storage import upsert_record

    original = RECORD_CENTRE.copy()
    original.update(
        source="open-meteo",
        observed_at="2026-12-22T12:00",
    )
    updated = original.copy()
    updated.update(
        temperature=21.0,
        observed_at="2026-12-22T13:00",
    )
    data = [original]

    assert upsert_record(data, updated) is True
    assert len(data) == 2
    assert data[0]["observed_at"] == "2026-12-22T12:00"
    assert data[1]["observed_at"] == "2026-12-22T13:00"


def test_identity_includes_observed_at_only_for_api():
    api = {
        "date": "22/12/2026",
        "zone": "Centro",
        "region": "Madrid",
        "source": "open-meteo",
        "observed_at": "2026-12-22T12:00",
    }
    api_later = {**api, "observed_at": "2026-12-22T13:00"}
    manual = {
        "date": "22/12/2026",
        "zone": "Centro",
        "region": "Madrid",
        "source": "manual",
        "observed_at": "2026-12-22T12:00",
    }
    manual_later = {**manual, "observed_at": "2026-12-22T13:00"}

    assert record_identity(api) != record_identity(api_later)
    assert record_identity(manual) == record_identity(manual_later)


def test_filter_by_zone_does_not_mutate_input():
    data = [RECORD_CENTRE, RECORD_NORTH]
    assert filter_by_zone(data, "Centro") == [RECORD_CENTRE]
    assert filter_by_zone(data, "Norte") == [RECORD_NORTH]
    assert filter_by_zone(data, "Sur") == []
    assert filter_by_zone(data) == data
    assert len(data) == 2
