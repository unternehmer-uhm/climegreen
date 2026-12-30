import json
import re
from types import SimpleNamespace

import pytest

from climegreen import appwrite_storage, web
from climegreen.appwrite import handle
from climegreen.appwrite_storage import TableStorage, install, row_id
from climegreen.storage import add_record, load_data, save_data

SEED = [
    {"date": "05/01/2025", "zone": "Centro", "temperature": 7.5, "humidity": 70.0, "wind": 20.0, "rain": 0.0},
    {"date": "05/01/2025", "zone": "Sur", "temperature": 4.3, "humidity": 76.2, "wind": 25.7, "rain": 0.0},
]
NEW = {"date": "06/01/2025", "zone": "Sur", "region": "Cádiz", "temperature": 21.5, "humidity": 55.0, "wind": 10.0, "rain": 0.0}


class FakeTables:
    """Minimal stand-in for the Appwrite TablesDB service."""

    def __init__(self):
        self.rows = {}
        self.upsert_sizes = []

    def list_rows(self, database_id, table_id, queries=None):
        rows = list(self.rows.items())
        for query in queries or []:
            match = re.fullmatch(
                r'\{"method":"equal","attribute":"(\w+)","values":\["(.*)"\]\}', query
            )
            if match:
                rows = [(row_id, row) for row_id, row in rows if row[match[1]] == match[2]]
        return SimpleNamespace(rows=[row for _, row in rows], total=len(rows))

    def upsert_rows(self, database_id, table_id, rows):
        self.upsert_sizes.append(len(rows))
        # TablesDB only accepts flat rows: the columns go next to $id.
        assert all("date" in row and "data" not in row for row in rows)
        for row in rows:
            self.rows[row["$id"]] = row


@pytest.fixture
def tables():
    return FakeTables()


def stored(tables, record):
    """Columns of a stored row, without the row ID."""
    return {name: value for name, value in tables.rows[row_id(record)].items() if name != "$id"}


def make_storage(tables):
    return TableStorage(tables, "climegreen", "mediciones")


def seed_file(tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(json.dumps(SEED), encoding="utf-8")
    return json_path


def test_row_id_is_stable_and_safe():
    assert row_id(SEED[0]) == "2025-01-05_centro_manual"
    assert re.fullmatch(r"[a-z0-9._-]+", row_id({"date": "1/2/2026", "zone": "Peña Ñú"}))


def test_load_data_seeds_empty_table_from_json(tables, tmp_path):
    storage = make_storage(tables)

    loaded = storage.load_data(seed_file(tmp_path))
    assert loaded[0]["record_key"] == "2025-01-05|centro|manual"
    assert len(tables.rows) == 2


def test_load_data_reads_rows_returned_as_sdk_models(tables):
    storage = make_storage(tables)
    tables.rows[row_id(SEED[0])] = {"$id": row_id(SEED[0]), "data": SEED[0]}

    class Row:
        def to_dict(self):
            return tables.rows[row_id(SEED[0])]

    class ModelTables:
        def list_rows(self, database_id, table_id, queries=None):
            return SimpleNamespace(rows=[Row()], total=1)

    loaded = TableStorage(
        ModelTables(),
        "climegreen",
        "mediciones",
    ).load_data()
    assert loaded[0]["record_key"] == "2025-01-05|centro|manual"


def test_load_data_reads_table_and_ignores_missing_file(tables, tmp_path):
    storage = make_storage(tables)
    storage.load_data(seed_file(tmp_path))

    loaded = storage.load_data(tmp_path / "missing.json")
    assert loaded[0]["record_key"] == "2025-01-05|centro|manual"


def test_add_and_save_store_new_record(tables):
    storage = make_storage(tables)
    data = [SEED[0]]
    tables.upsert_rows(None, None, [{"$id": row_id(SEED[0]), **SEED[0]}])

    assert storage.add_record(data, NEW) is True
    storage.save_data(None, data + [NEW])

    stored_new = stored(tables, NEW)
    assert stored_new["record_key"] == "2025-01-06|sur|cadiz|manual"
    assert stored_new["region"] == "Cádiz"


def test_add_record_rejects_existing_date_and_zone(tables):
    storage = make_storage(tables)
    tables.upsert_rows(None, None, [{"$id": row_id(SEED[0]), **SEED[0]}])

    assert storage.add_record([], SEED[0]) is False
    storage.save_data(None, [])
    assert len(tables.rows) == 1


def test_large_seeds_are_written_in_batches(tables, tmp_path):
    json_path = tmp_path / "big.json"
    json_path.write_text(json.dumps(SEED * 60), encoding="utf-8")

    make_storage(tables).load_data(json_path)

    assert tables.upsert_sizes == [50, 50, 20]


@pytest.fixture
def json_storage_web():
    """Restore web.py's own storage functions after a test swaps them."""
    yield
    web.load_data, web.add_record, web.save_data = load_data, add_record, save_data


def test_install_without_table_keeps_json_storage(tables, monkeypatch, json_storage_web):
    for name in ("CLIMEGREEN_DATABASE_ID", "CLIMEGREEN_TABLE_ID"):
        monkeypatch.delenv(name, raising=False)

    assert install(web) is None
    assert web.load_data is load_data


def test_install_swaps_storage_for_the_table_version(tables, json_storage_web, tmp_path):
    storage = make_storage(tables)
    original = (web.load_data, web.add_record, web.save_data)

    assert install(web, storage) is storage
    assert (web.load_data, web.add_record, web.save_data) == (
        storage.load_data,
        storage.add_record,
        storage.save_data,
    )
    assert original == (load_data, add_record, save_data)


def test_form_post_is_saved_in_the_table(tables, json_storage_web, tmp_path):
    from urllib.parse import urlencode

    install(web, make_storage(tables))
    web.app.config["JSON_PATH"] = seed_file(tmp_path)
    form = {"date": "06/01/2025", "zone": "Sur", "region": "Cádiz", "temperature": "21.5", "humidity": "55", "wind": "10", "rain": "0"}
    request = SimpleNamespace(
        method="POST",
        path="/",
        query_string="",
        headers={"host": "climegreen.fra.appwrite.run", "content-type": "application/x-www-form-urlencoded"},
        scheme="https",
        host="climegreen.fra.appwrite.run",
        port=443,
        body_binary=urlencode(form).encode("utf-8"),
    )

    status, headers, body = handle(web.app, request)

    assert status == 200
    assert "Registro guardado correctamente".encode("utf-8") in body
    assert row_id(NEW) in tables.rows
    assert stored(tables, SEED[0])["record_key"] == "2025-01-05|centro|manual"


def test_table_storage_needs_the_appwrite_environment(monkeypatch):
    monkeypatch.setenv("CLIMEGREEN_DATABASE_ID", "climegreen")
    monkeypatch.delenv("CLIMEGREEN_TABLE_ID", raising=False)

    assert appwrite_storage.table_storage() is None


def test_table_storage_is_built_when_database_and_table_are_set(monkeypatch):
    monkeypatch.setenv("CLIMEGREEN_DATABASE_ID", "climegreen")
    monkeypatch.setenv("CLIMEGREEN_TABLE_ID", "mediciones")

    storage = appwrite_storage.table_storage()

    assert isinstance(storage, TableStorage)
    assert (storage._database_id, storage._table_id) == ("climegreen", "mediciones")


def test_lazy_tables_builds_a_fresh_client_on_every_call():
    built = []

    class Service:
        def list_rows(self):
            return "ok"

    proxy = appwrite_storage.LazyTables(lambda: built.append(1) or Service())

    assert proxy.list_rows() == "ok"
    assert proxy.list_rows() == "ok"
    assert len(built) == 2


def test_request_key_is_remembered():
    appwrite_storage.set_request_key("first")
    assert appwrite_storage._request_key == "first"

    appwrite_storage.set_request_key(None)
    assert appwrite_storage._request_key == "first"
