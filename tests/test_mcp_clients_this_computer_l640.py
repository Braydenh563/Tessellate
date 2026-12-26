"""Runs the endpoint and reads the route table: a tool-server token is minted and restored from this computer only (L-general-640),
and in Docker the host counts as this computer (L-general-7805, L-general-7807)."""

from __future__ import annotations

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from tessellate.api import routes_mcp, this_computer
from tessellate.api.this_computer import this_computer_only


def _guards(path):
    return {getattr(d.dependency, "__name__", "") for r in routes_mcp.router.routes
            if getattr(r, "path", "") == path and "DELETE" not in r.methods and "GET" not in r.methods
            for d in r.dependencies}


@pytest.mark.parametrize("path", ["/mcp-clients", "/mcp-clients/{client_id}/restore"])
def test_minting_and_restoring_carry_the_guard(path):
    assert "this_computer_only" in _guards(path)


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


def _request(host, **headers):
    raw = [(k.replace("_", "-").encode(), v.encode()) for k, v in {"host": "localhost:8000", **headers}.items()]
    return Request({"type": "http", "method": "POST", "path": "/", "headers": raw, "client": (host, 50000)})


def _refused(request) -> bool:
    try:
        this_computer_only(request)
    except HTTPException as exc:
        return exc.status_code == 403
    return False


def test_docker_host_may_mint_through_the_published_port(monkeypatch):
    monkeypatch.setenv(this_computer.PUBLISHED_ENV, "1")
    monkeypatch.setattr(this_computer, "default_gateway", lambda: "172.18.0.1")
    monkeypatch.setattr(this_computer, "in_a_container", lambda: True)
    assert not _refused(_request("172.18.0.1"))
    assert _refused(_request("203.0.113.9"))
    assert _refused(_request("172.18.0.1", x_forwarded_for="192.168.1.20"))


def test_without_the_marker_a_private_address_is_still_another_device(monkeypatch):
    monkeypatch.delenv(this_computer.PUBLISHED_ENV, raising=False)
    assert _refused(_request("172.18.0.1"))
