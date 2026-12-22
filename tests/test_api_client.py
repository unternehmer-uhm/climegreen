"""Unit tests for HTTP retries and structured API responses."""

import requests

from climegreen.api_client import ApiClient


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(
                f"{self.status_code} error",
                response=self,
            )

    def json(self):
        return self._payload


class RetrySession:
    def __init__(self):
        self.statuses = [429, 503, 200]
        self.calls = 0

    def get(self, *args, **kwargs):
        status = self.statuses[self.calls]
        self.calls += 1
        return FakeResponse(status, {"current": {"temperature_2m": 21}})


def test_http_429_and_503_are_retried(monkeypatch):
    session = RetrySession()
    monkeypatch.setattr("climegreen.api_client.time.sleep", lambda _seconds: None)
    client = ApiClient(
        weather_base_url="https://example.test",
        geocoding_base_url="https://geocoding.test",
        max_retries=2,
        retry_delay=0,
        session=session,
    )

    result = client.get_weather("forecast")

    assert session.calls == 3
    assert result["current"]["temperature_2m"] == 21
