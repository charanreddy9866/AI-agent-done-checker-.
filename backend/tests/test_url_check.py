import socket
from typing import Any

import httpx
import pytest

from app.url_check import probe_url


def resolve_to(monkeypatch: pytest.MonkeyPatch, *addresses: str) -> None:
    def fake(_host: str, port: int, **_kwargs: Any) -> list[Any]:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port)) for address in addresses]

    monkeypatch.setattr(socket, "getaddrinfo", fake)


def never(_request: httpx.Request) -> httpx.Response:
    raise AssertionError("no request expected")


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.5",
        "192.168.1.1",
        "169.254.169.254",
        "100.64.0.1",
        "0.0.0.0",
        "::1",
        "fd00::1",
        "::ffff:127.0.0.1",
        "224.0.0.1",
    ],
)
def test_internal_addresses_are_never_opened(monkeypatch: pytest.MonkeyPatch, address: str) -> None:
    resolve_to(monkeypatch, address)
    result = probe_url("https://example.com/", 1, httpx.MockTransport(never))
    assert not result.ok
    assert result.status_code is None


def test_one_internal_address_among_public_ones_is_enough_to_refuse(monkeypatch: pytest.MonkeyPatch) -> None:
    resolve_to(monkeypatch, "93.184.216.34", "10.0.0.1")
    assert not probe_url("https://example.com/", 1, httpx.MockTransport(never)).ok


@pytest.mark.parametrize(
    "url",
    ["http://example.com", "https://example.com:8443/", "file:///etc/passwd", "https://", "https://[bad"],
)
def test_other_schemes_and_ports_are_refused(url: str) -> None:
    assert not probe_url(url, 1, httpx.MockTransport(never)).ok


def test_the_checked_address_is_the_one_used(monkeypatch: pytest.MonkeyPatch) -> None:
    resolve_to(monkeypatch, "93.184.216.34")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "93.184.216.34"
        assert request.headers["host"] == "example.com"
        assert request.extensions["sni_hostname"] == "example.com"
        return httpx.Response(200)

    result = probe_url("https://example.com/page", 1, httpx.MockTransport(handler))
    assert (result.ok, result.status_code) == (True, 200)


def test_redirects_are_not_followed(monkeypatch: pytest.MonkeyPatch) -> None:
    resolve_to(monkeypatch, "93.184.216.34")
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(302, headers={"Location": "http://169.254.169.254/"})

    result = probe_url("https://example.com/", 1, httpx.MockTransport(handler))
    assert (result.ok, result.status_code, len(calls)) == (False, None, 1)


def test_errors_and_timeouts(monkeypatch: pytest.MonkeyPatch) -> None:
    resolve_to(monkeypatch, "93.184.216.34")
    missing = probe_url("https://example.com/", 1, httpx.MockTransport(lambda _r: httpx.Response(404)))
    assert (missing.ok, missing.status_code) == (False, 404)

    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("slow", request=request)

    assert probe_url("https://example.com/", 1, httpx.MockTransport(slow)).status_code is None
