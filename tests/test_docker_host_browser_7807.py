"""L-general-7807: in the Docker setup the host's own browser is this computer, and nothing else is."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from tessellate.api import this_computer as tc
from tessellate.api.routes_auth import _from_this_computer

GATEWAY = "172.18.0.1"


@pytest.fixture(autouse=True)
def published(monkeypatch):
    monkeypatch.setenv(tc.PUBLISHED_ENV, "1")
    monkeypatch.setattr(tc.netid, "gateway", lambda: GATEWAY)
    monkeypatch.setattr(tc, "in_a_container", lambda: True)
    monkeypatch.delenv("TESSELLATE_ALLOWED_HOSTS", raising=False)


def _request(client: str = GATEWAY, **headers: str) -> Request:
    headers = {"host": "localhost:8000", **headers}
    raw = [(k.replace("_", "-").encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "method": "POST", "path": "/", "scheme": "http", "headers": raw,
                    "client": (client, 50000), "server": ("172.18.0.2", 8000)})


@pytest.mark.parametrize("host", ["localhost:8000", "127.0.0.1:8000", "[::1]:8000", "localhost", "127.0.0.1:9123"])
def test_the_hosts_browser_is_this_computer_for_every_control(host):
    request = _request(host=host)
    assert not tc.is_another_device(request)
    assert tc.this_computer_only(request) is None
    assert _from_this_computer(request)


@pytest.mark.parametrize("peer", ["172.18.0.3", "172.17.0.1", "10.0.0.1", "192.168.1.20", "203.0.113.9"])
def test_only_the_containers_own_gateway_is_the_host(peer):
    assert tc.is_another_device(_request(peer))
    assert not _from_this_computer(_request(peer))


@pytest.mark.parametrize("header", ["forwarded", "x_forwarded_for", "x_forwarded_host", "x_forwarded_proto", "x_real_ip"])
def test_a_forwarded_request_is_another_device(header):
    assert tc.is_another_device(_request(**{header: "203.0.113.9"}))


@pytest.mark.parametrize("host", ["192.168.1.5:8000", "notes.example.com", "localhost.evil.example", "172.18.0.2:8000", ""])
def test_the_host_named_must_be_this_computer(host):
    assert tc.is_another_device(_request(host=host))
    assert not _from_this_computer(_request(host=host))


@pytest.mark.parametrize("origin", ["http://evil.example", "http://192.168.1.5:8000", "null"])
def test_an_origin_from_elsewhere_is_another_device(origin):
    assert tc.is_another_device(_request(origin=origin))
    assert not tc.is_another_device(_request(origin="http://localhost:8000"))


@pytest.mark.parametrize("value", [None, "0", "", "true"])
def test_without_the_loopback_publish_the_gateway_is_another_device(monkeypatch, value):
    if value is None:
        monkeypatch.delenv(tc.PUBLISHED_ENV)
    else:
        monkeypatch.setenv(tc.PUBLISHED_ENV, value)
    assert tc.is_another_device(_request())
    assert not _from_this_computer(_request())


def test_no_known_gateway_trusts_nobody(monkeypatch):
    monkeypatch.setattr(tc.netid, "gateway", lambda: "")
    assert tc.is_another_device(_request())


def test_a_named_proxy_turns_the_trust_off(monkeypatch):
    monkeypatch.setenv("TESSELLATE_ALLOWED_HOSTS", "notes.example.com")
    assert tc.is_another_device(_request())


def test_outside_a_container_the_gateway_is_a_router(monkeypatch):
    monkeypatch.setattr(tc, "in_a_container", lambda: False)
    assert tc.is_another_device(_request())


def test_the_gateway_is_read_from_the_route_table(tmp_path):
    (tmp_path / "route").write_text("Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\n"
                                    "eth0\t000012AC\t00000000\t0001\t0\t0\t0\t0000FFFF\n"
                                    "eth0\t00000000\t010012AC\t0003\t0\t0\t0\t00000000\n")
    assert tc.netid.gateway_linux(tmp_path) == GATEWAY
    assert tc.netid.gateway_linux(tmp_path / "missing") == ""


def test_what_runs_a_program_or_opens_a_window_is_held_back_and_says_why():
    """L-general-9202: it would happen inside the container, where nobody sees it."""
    with pytest.raises(HTTPException) as caught:
        tc.runs_on_this_computer(_request())
    assert (caught.value.status_code, caught.value.detail) == (403, tc.CONTAINER_REFUSAL)
    with pytest.raises(HTTPException) as caught:
        tc.runs_on_this_computer(_request("192.168.1.20"))
    assert caught.value.detail == tc.REFUSAL


def test_a_browser_on_this_computer_outside_docker_runs_programs():
    assert tc.runs_on_this_computer(_request("127.0.0.1")) is None


def test_the_tool_server_takes_the_gateway_and_no_other_private_address():
    from tessellate.api.routes_mcp import _from_this_computer as tool_server_here

    assert tool_server_here(_request())
    assert not tool_server_here(_request("172.18.0.5"))
    assert not tool_server_here(_request("192.168.1.20"))
