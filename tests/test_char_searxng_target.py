"""Characterisation of websearch._searxng_target (complexity seed L-world-class-916):
which addresses are refused, which resolved address is pinned and what the Host header says."""

from __future__ import annotations

import ipaddress

import pytest

from tessellate.search import websearch


def _resolve(monkeypatch, *ips):
    monkeypatch.setattr(websearch, "_host_addresses", lambda host: [ipaddress.ip_address(i) for i in ips])


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not-a-url",
        "ftp://localhost:8888",
        "http://",
        "http://user@localhost:8888",
        "http://user:pw@localhost:8888",
        "http://local host:8888",
        "http://localhost:0",
        "http://localhost:65536",
        "http://localhost:abc",
    ],
)
def test_a_malformed_or_unsafe_address_is_refused_before_any_lookup(monkeypatch, url):
    monkeypatch.setattr(websearch, "_host_addresses", lambda host: pytest.fail("looked up"))
    assert websearch._searxng_target(url) is None


def test_a_name_that_does_not_resolve_is_refused(monkeypatch):
    _resolve(monkeypatch)
    assert websearch._searxng_target("http://searx.lan:8080") is None


def test_every_address_must_be_internal_not_just_one(monkeypatch):
    _resolve(monkeypatch, "127.0.0.1", "93.184.216.34")
    assert websearch._searxng_target("http://mixed.example:8080") is None


def test_ipv4_is_pinned_over_ipv6_when_both_resolve(monkeypatch):
    _resolve(monkeypatch, "::1", "127.0.0.1")
    url, headers = websearch._searxng_target("http://localhost:8888")
    assert url == "http://127.0.0.1:8888/search" and headers["Host"] == "localhost:8888"


def test_an_ipv6_only_answer_is_bracketed(monkeypatch):
    _resolve(monkeypatch, "::1")
    url, _ = websearch._searxng_target("http://localhost:8888", "/x")
    assert url == "http://[::1]:8888/x"


def test_a_missing_port_is_the_scheme_default_but_the_host_header_stays_bare(monkeypatch):
    _resolve(monkeypatch, "127.0.0.1")
    url, headers = websearch._searxng_target("http://localhost")
    assert url == "http://127.0.0.1:80/search" and headers["Host"] == "localhost"
    url, headers = websearch._searxng_target("https://localhost")
    assert url == "https://127.0.0.1:443/search" and headers["Host"] == "localhost"


def test_the_privacy_headers_ride_along(monkeypatch):
    _resolve(monkeypatch, "127.0.0.1")
    _, headers = websearch._searxng_target("http://localhost:1")
    assert {k: v for k, v in headers.items() if k != "Host"} == dict(websearch.PRIVACY_HEADERS)
