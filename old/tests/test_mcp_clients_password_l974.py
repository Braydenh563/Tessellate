"""Minting a tool-server token asks for the password when one is set (L-general-974)."""

from __future__ import annotations

from tessellate.core import mcp_clients


def _setup(client, password="first-pass"):
    token = client.post("/auth/setup", json={"password": password}).json()["token"]
    return {"X-Auth-Token": token}


def test_no_password_set_mints_without_one(client):
    reply = client.post("/mcp-clients", json={"name": "Editor"})
    assert reply.status_code == 200


def test_a_password_set_refuses_a_missing_or_wrong_one(client):
    headers = _setup(client)
    missing = client.post("/mcp-clients", json={"name": "Editor"}, headers=headers)
    wrong = client.post("/mcp-clients", json={"name": "Editor", "current_password": "nope"}, headers=headers)
    assert (missing.status_code, wrong.status_code) == (401, 401)
    assert mcp_clients.listing() == []


def test_the_right_password_mints(client):
    headers = _setup(client)
    reply = client.post("/mcp-clients", json={"name": "Editor", "current_password": "first-pass"}, headers=headers)
    assert reply.status_code == 200
    assert mcp_clients.match(reply.json()["token"]) is not None


def test_wrong_passwords_count_toward_the_throttle(client):
    headers = _setup(client)
    codes = {
        client.post("/mcp-clients", json={"name": "E", "current_password": "x"}, headers=headers).status_code
        for _ in range(12)
    }
    assert 429 in codes
