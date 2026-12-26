"""`/mcp-servers/{name}` routes over a fake stdio server: remove, refresh, switch tools (each with its refusal)."""

from __future__ import annotations

from tessellate.core import egress
from tests.test_mcp_tools_2033 import fake  # noqa: F401  (the fixture: a fake stdio server and an in-memory store)


def _add(ai_client, command):
    made = ai_client.post("/mcp-servers", json={"name": "fake", "command": command})
    assert made.status_code == 200, made.text


def test_refresh_lists_the_tools_and_refuses_an_unknown_name_or_the_offline_lock(ai_client, fake, monkeypatch):  # noqa: F811
    _add(ai_client, fake)
    name = "fake"
    got = ai_client.post(f"/mcp-servers/{name}/refresh")
    assert got.status_code == 200 and [t["name"] for t in got.json()["tools"]] == ["echo", "other"]
    assert got.json()["enabled"] == []
    reply = ai_client.post("/mcp-servers/nope/refresh")
    assert reply.status_code == 400
    monkeypatch.setattr(egress, "offline_lock", lambda: True)
    locked = ai_client.post(f"/mcp-servers/{name}/refresh")
    assert locked.status_code == 400 and "Offline lock" in locked.json()["detail"]


def test_switching_tools_keeps_only_listed_ones_and_refuses_an_unknown_name(ai_client, fake):  # noqa: F811
    _add(ai_client, fake)
    name = "fake"
    ai_client.post(f"/mcp-servers/{name}/refresh")
    on = ai_client.put(f"/mcp-servers/{name}/tools", json={"tools": ["echo"]})
    assert on.status_code == 200 and on.json()["enabled"] == ["echo"]
    listed = ai_client.get("/mcp-servers").json()["servers"]
    assert listed[0]["enabled"] == ["echo"]
    reply = ai_client.put("/mcp-servers/nope/tools", json={"tools": []})
    assert reply.status_code == 400


def test_removing_a_server_drops_it_and_an_unknown_name_is_refused(ai_client, fake):  # noqa: F811
    _add(ai_client, fake)
    name = "fake"
    gone = ai_client.delete(f"/mcp-servers/{name}")
    assert gone.status_code == 200 and gone.json() == {"ok": True}
    assert ai_client.get("/mcp-servers").json()["servers"] == []
    reply = ai_client.delete(f"/mcp-servers/{name}")
    assert reply.status_code == 400
