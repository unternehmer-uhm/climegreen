"""AWS Lambda entry point for ClimeGreen.

This file lives with the Terraform deployment on purpose: it adapts the
existing Flask application in ``src/climegreen`` to Lambda and DynamoDB
without modifying the application, tests, scripts or data.
"""

from __future__ import annotations

import base64
import csv
import hmac
import io
import os
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import ClientError

Record = dict[str, Any]
MEASUREMENTS = ("temperature", "humidity", "wind", "rain")
TABLE_NAME = os.environ["CLIMEGREEN_TABLE_NAME"]
SEED_CSV = Path(__file__).resolve().parent / "seed.csv"

_table = boto3.resource("dynamodb").Table(TABLE_NAME)
_pending: Record | None = None


def _iso_date(value: object) -> str:
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return text


def _to_record(item: dict[str, Any]) -> Record:
    record: Record = {"date": item["date"], "zone": item["zone"]}
    for name in MEASUREMENTS:
        record[name] = float(item[name])
    return record


def _seed() -> list[Record]:
    records: list[Record] = []
    if not SEED_CSV.is_file():
        return records
    with SEED_CSV.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            records.append(
                {
                    "date": row["fecha"],
                    "zone": row["zona"],
                    "temperature": float(row["temperatura_media_c"]),
                    "humidity": float(row["humedad_pct"]),
                    "wind": float(row["viento_kmh"]),
                    "rain": float(row["precipitacion_mm"]),
                }
            )
    with _table.batch_writer() as batch:
        for record in records:
            batch.put_item(
                Item={
                    "zone": record["zone"],
                    "date": record["date"],
                    **{name: Decimal(str(record[name])) for name in MEASUREMENTS},
                }
            )
    return records


def load_data(json_path: str | Path | None = None) -> list[Record]:
    """Same contract as ``climegreen.storage.load_data``."""
    items: list[dict[str, Any]] = []
    response = _table.scan()
    items.extend(response.get("Items", []))
    while "LastEvaluatedKey" in response:
        response = _table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items", []))
    if not items:
        return _seed()
    return [_to_record(item) for item in items]


def add_record(data: list[Record], record: Record) -> bool:
    """Same contract as ``climegreen.storage.add_record``."""
    global _pending
    iso = _iso_date(record.get("date", ""))
    zone = str(record.get("zone", ""))
    if any(
        _iso_date(existing.get("date", "")) == iso
        and str(existing.get("zone", "")) == zone
        for existing in data
    ):
        _pending = None
        return False
    found = _table.get_item(Key={"zone": zone, "date": iso}).get("Item")
    _pending = None if found else {**record, "date": iso, "zone": zone}
    return found is None


def save_data(json_path: str | Path | None, data: list[Record]) -> None:
    """Store the record accepted by the last ``add_record`` call."""
    global _pending
    if _pending is None:
        return
    try:
        _table.put_item(
            Item={
                "zone": _pending["zone"],
                "date": _pending["date"],
                **{name: Decimal(str(_pending[name])) for name in MEASUREMENTS},
            },
            ConditionExpression="attribute_not_exists(zone) AND attribute_not_exists(#d)",
            ExpressionAttributeNames={"#d": "date"},
        )
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
    _pending = None


# Install DynamoDB storage in place of the JSON functions web.py imported,
# the same pattern the Appwrite adapter uses, without touching src/.
from climegreen import web as _web  # noqa: E402

_web.load_data = load_data
_web.add_record = add_record
_web.save_data = save_data
_app = _web.app


def _wsgi_environ(event: dict[str, Any]) -> dict[str, Any]:
    http = event.get("requestContext", {}).get("http", {})
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    body = event.get("body") or ""
    raw = base64.b64decode(body) if event.get("isBase64Encoded") else body.encode()
    environ: dict[str, Any] = {
        "REQUEST_METHOD": http.get("method", "GET"),
        "SCRIPT_NAME": "",
        "PATH_INFO": event.get("rawPath") or "/",
        "QUERY_STRING": event.get("rawQueryString") or "",
        "SERVER_NAME": headers.get("host", "localhost"),
        "SERVER_PORT": "443",
        "SERVER_PROTOCOL": http.get("protocol", "HTTP/1.1"),
        "wsgi.version": (1, 0),
        "wsgi.url_scheme": "https",
        "wsgi.input": io.BytesIO(raw),
        "wsgi.errors": sys.stderr,
        "wsgi.multithread": False,
        "wsgi.multiprocess": False,
        "wsgi.run_once": False,
        "CONTENT_LENGTH": str(len(raw)),
    }
    if "content-type" in headers:
        environ["CONTENT_TYPE"] = headers["content-type"]
    for name, value in headers.items():
        environ["HTTP_" + name.upper().replace("-", "_")] = value
    cookies = event.get("cookies") or []
    if cookies:
        environ["HTTP_COOKIE"] = "; ".join(cookies)
    return environ


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    # Only CloudFront knows the secret header; direct hits on the raw
    # Lambda function URL are rejected without running the app.
    secret = os.environ.get("CLIMEGREEN_ORIGIN_SECRET", "")
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    if not secret or not hmac.compare_digest(headers.get("x-climegreen-origin", ""), secret):
        return {
            "statusCode": 403,
            "headers": {"Content-Type": "text/plain; charset=utf-8"},
            "body": "Forbidden",
            "isBase64Encoded": False,
        }
    status: dict[str, Any] = {}
    chunks: list[bytes] = []

    def start_response(status_line: str, response_headers: list[tuple[str, str]], exc_info=None):
        status["code"] = int(status_line.split(" ", 1)[0])
        status["headers"] = response_headers
        return chunks.append

    result = _app.wsgi_app(_wsgi_environ(event), start_response)
    try:
        chunks.extend(result)
    finally:
        if hasattr(result, "close"):
            result.close()
    body = b"".join(chunks)
    headers = {name: value for name, value in status.get("headers", [])}
    content_type = headers.get("Content-Type", "")
    is_text = content_type.startswith(("text/", "application/json", "application/javascript"))
    return {
        "statusCode": status.get("code", 500),
        "headers": headers,
        "body": body.decode("utf-8", "replace") if is_text else base64.b64encode(body).decode(),
        "isBase64Encoded": not is_text,
    }
