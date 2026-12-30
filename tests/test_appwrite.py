import re
from types import SimpleNamespace
from urllib.parse import urlencode

from climegreen.appwrite import build_environ, handle
from climegreen.web import create_app

RECORDS = [
    {
        "date": "05/01/2025",
        "zone": "Centro",
        "temperature": 7.5,
        "humidity": 70.0,
        "wind": 20.0,
        "rain": 0.0,
    }
]


def make_request(method="GET", path="/", query=None, body=b"", headers=None):
    return SimpleNamespace(
        method=method,
        path=path,
        query_string=urlencode(query or {}),
        headers={"host": "climegreen.fra.appwrite.run", "content-type": "application/x-www-form-urlencoded", **(headers or {})},
        scheme="https",
        host="climegreen.fra.appwrite.run",
        port=443,
        body_binary=body,
    )


def make_app(tmp_path):
    json_path = tmp_path / "datos.json"
    json_path.write_text(__import__("json").dumps(RECORDS), encoding="utf-8")
    return create_app(json_path)


def test_build_environ_maps_request(tmp_path):
    body = b"zone=Centro"
    environ = build_environ(make_request("POST", "/estadisticas", query={"alerts": "1"}, body=body))

    assert environ["REQUEST_METHOD"] == "POST"
    assert environ["PATH_INFO"] == "/estadisticas"
    assert environ["QUERY_STRING"] == "alerts=1"
    assert environ["CONTENT_LENGTH"] == str(len(body))
    assert environ["CONTENT_TYPE"] == "application/x-www-form-urlencoded"
    assert environ["HTTP_HOST"] == "climegreen.fra.appwrite.run"
    assert environ["wsgi.url_scheme"] == "https"
    assert environ["wsgi.input"].read() == body


def test_handle_serves_index(tmp_path):
    status, headers, body = handle(make_app(tmp_path), make_request())

    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    assert "Centro".encode("utf-8") in body


def test_handle_serves_static_file(tmp_path):
    status, headers, body = handle(make_app(tmp_path), make_request(path="/static/styles.css"))

    assert status == 200
    assert "css" in headers["Content-Type"]
    assert b":" in body


def test_handle_exports_csv(tmp_path):
    status, headers, body = handle(
        make_app(tmp_path), make_request(path="/export/mediciones", query={"zone": "Sur"})
    )

    assert status == 200
    assert "attachment" in headers["Content-Disposition"]
    assert body.decode("utf-8-sig").startswith("Fecha,Zona")


def test_handle_saves_form_record(tmp_path):
    app = make_app(tmp_path)
    form = {
        "date": "06/01/2025",
        "zone": "Sur",
        "region": "Cádiz",
        "temperature": "21.5",
        "humidity": "55",
        "wind": "10",
        "rain": "0",
    }
    status, headers, body = handle(
        app, make_request("POST", body=urlencode(form).encode("utf-8"))
    )

    assert status == 200
    assert "Registro guardado correctamente".encode("utf-8") in body
    assert re.search(rb"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", body)
    saved = __import__("json").loads(
        (tmp_path / "datos.json").read_text(encoding="utf-8")
    )
    assert len(saved) == 2
    assert saved[-1]["region"] == "Cádiz"
    assert saved[-1]["source"] == "manual"
    assert len(saved[-1]["observed_at"]) == 16
    assert "T" in saved[-1]["observed_at"]


def test_handle_reports_invalid_record(tmp_path):
    form = {"date": "06/01/2025", "zone": "Sur", "region": "Cádiz", "temperature": "abc", "humidity": "55", "wind": "10", "rain": "0"}
    status, headers, body = handle(
        make_app(tmp_path), make_request("POST", body=urlencode(form).encode("utf-8"))
    )

    assert status == 200
    assert "Todos los campos num".encode("utf-8") in body
