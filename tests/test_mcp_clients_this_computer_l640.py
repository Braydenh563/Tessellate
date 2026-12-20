"""Runs the endpoint and reads the route table: a tool-server token is minted and restored from this computer only (L-general-640)."""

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
