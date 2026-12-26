"""Runs the endpoint and reads the route table: a tool-server token is minted and restored from this computer only (L-general-640),
or in Docker from the host through the loopback-published port (L-general-7805)."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from tessellate.api import routes_mcp
from tessellate.api.this_computer import this_computer_only


def _guards(path):
    return {getattr(d.dependency, "__name__", "") for r in routes_mcp.router.routes
            if getattr(r, "path", "") == path and "DELETE" not in r.methods and "GET" not in r.methods
            for d in r.dependencies}


@pytest.mark.parametrize("path", ["/mcp-clients", "/mcp-clients/{client_id}/restore"])
def test_minting_and_restoring_carry_the_guard(path):
    assert "_this_computer_or_docker_host" in _guards(path)


def test_the_guard_refuses_a_device_on_the_network():
    lan = Request({"type": "http", "method": "POST", "path": "/", "headers": [], "client": ("192.168.1.20", 50000)})
    with pytest.raises(HTTPException) as refused:
        this_computer_only(lan)
    assert refused.value.status_code == 403


def test_this_computer_still_mints_and_restores(client):
    cid = client.post("/mcp-clients", json={"name": "Editor"}).json()["client"]["id"]
    revoked = client.delete(f"/mcp-clients/{cid}")
    restored = client.post(f"/mcp-clients/{cid}/restore")
    assert (revoked.status_code, restored.status_code) == (200, 200)


def _request(client, **headers):
    raw = [(k.replace("_", "-").encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "method": "POST", "path": "/", "headers": raw, "client": (client, 50000)})


def _refused(request) -> bool:
    try:
        routes_mcp._this_computer_or_docker_host(request)
    except HTTPException as exc:
        return exc.status_code == 403
    return False


@pytest.fixture
def docker(monkeypatch):
    monkeypatch.setenv(routes_mcp.PUBLISHED_ENV, "1")
    monkeypatch.setattr(routes_mcp.netid, "gateway", lambda: "172.18.0.1")


@pytest.mark.parametrize("host", ["localhost:8000", "127.0.0.1:8000", "[::1]:8000"])
def test_docker_host_may_mint_through_the_published_port(docker, host):
    assert not _refused(_request("172.18.0.1", host=host))


@pytest.mark.parametrize("client, headers", [
    ("192.168.1.20", {"host": "localhost:8000"}),  # a device on the network, the port republished to it
    ("172.18.0.1", {"host": "192.168.1.10:8000"}),  # the same through Docker's own proxy, which hides its address
    ("172.18.0.5", {"host": "localhost:8000"}),  # another container on the bridge
    ("203.0.113.9", {"host": "localhost:8000"}),
    ("172.18.0.1", {"host": "localhost:8000", "x_forwarded_for": "192.168.1.20"}),
    ("172.18.0.1", {}),
])
def test_no_other_device_mints_whatever_the_marker_says(docker, client, headers):
    assert _refused(_request(client, **headers))


def test_a_gateway_that_cannot_be_read_refuses(docker, monkeypatch):
    monkeypatch.setattr(routes_mcp.netid, "gateway", lambda: "")
    assert _refused(_request("172.18.0.1", host="localhost:8000"))


def test_without_the_marker_the_gateway_is_still_another_device(docker, monkeypatch):
    monkeypatch.delenv(routes_mcp.PUBLISHED_ENV)
    assert _refused(_request("172.18.0.1", host="localhost:8000"))
