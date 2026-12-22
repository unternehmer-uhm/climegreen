"""Unit tests for JSON persistence."""

import json

from climegreen.storage import add_record, filter_by_zone, load_data, save_data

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
    assert load_data(path) == [RECORD_CENTRE]


def test_load_missing_file(tmp_path):
    assert load_data(tmp_path / "missing.json") == []


def test_load_corrupt_json(tmp_path):
    path = tmp_path / "data.json"
    path.write_text("invalid JSON", encoding="utf-8")
    assert load_data(path) == []


def test_save_preserves_existing_records(tmp_path):
    path = tmp_path / "data.json"
    save_data(path, [RECORD_CENTRE])
    data = load_data(path)
    assert add_record(data, RECORD_NORTH)
    save_data(path, data)
    assert load_data(path) == [RECORD_CENTRE, RECORD_NORTH]


def test_backup_is_created(tmp_path):
    path = tmp_path / "data.json"
    save_data(path, [RECORD_CENTRE])
    save_data(path, [RECORD_CENTRE, RECORD_NORTH])
    assert load_data(tmp_path / "data.json.bak") == [RECORD_CENTRE]


def test_duplicate_is_rejected():
    data = [RECORD_CENTRE.copy()]
    duplicate = RECORD_CENTRE.copy()
    duplicate["temperature"] = 20.0
    assert add_record(data, duplicate) is False
    assert data == [RECORD_CENTRE]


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


def test_api_record_is_replaced_when_reingested():
    from climegreen.storage import upsert_record

    original = RECORD_CENTRE.copy()
    original["source"] = "open-meteo"
    updated = original.copy()
    updated["temperature"] = 21.0
    data = [original]

    assert upsert_record(data, updated) is True
    assert data[0]["temperature"] == 21.0


def test_filter_by_zone_does_not_mutate_input():
    data = [RECORD_CENTRE, RECORD_NORTH]
    assert filter_by_zone(data, "Centro") == [RECORD_CENTRE]
    assert filter_by_zone(data, "Norte") == [RECORD_NORTH]
    assert filter_by_zone(data, "Sur") == []
    assert filter_by_zone(data) == data
    assert len(data) == 2
