import pytest
import requests

import fetcher


class FakeResponse:
    def __init__(self, text="", status_code=200):
        self.text = text
        self.status_code = status_code
        self.encoding = None

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"{self.status_code} error")


def test_fetch_page_returns_text(monkeypatch):
    monkeypatch.setattr(
        fetcher.requests, "get", lambda *args, **kwargs: FakeResponse("<html>ok</html>")
    )
    assert fetcher.fetch_page("https://example.com") == "<html>ok</html>"


def test_fetch_page_http_error_returns_none(monkeypatch):
    monkeypatch.setattr(
        fetcher.requests, "get", lambda *args, **kwargs: FakeResponse("", status_code=404)
    )
    assert fetcher.fetch_page("https://example.com") is None


@pytest.mark.parametrize(
    "error",
    [
        requests.exceptions.ConnectionError("no connection"),
        requests.exceptions.Timeout("timed out"),
    ],
)
def test_fetch_page_network_errors_return_none(monkeypatch, error):
    def fake_get(*args, **kwargs):
        raise error

    monkeypatch.setattr(fetcher.requests, "get", fake_get)
    assert fetcher.fetch_page("https://example.com") is None