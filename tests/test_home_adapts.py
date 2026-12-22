"""Home adapts (L-general-2323): widget order and the starting tab follow use; a moved widget keeps its place."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import adapt, adapt_home
from tessellate.api import routes_adapt
from tessellate.core import deps
from tests._app_js import JS_DIR

T0 = datetime(2026, 12, 21, 9, 0)
VIEW = {"widgets": ["recent", "pinned", "capture"], "tabs": ["dashboard", "notes", "graph"]}


@pytest.fixture()
def clock(monkeypatch):
    now = [T0]
    monkeypatch.setattr(routes_adapt, "_now", lambda: now[0])
    return now


def _use(client, kind, name, times):
    for _ in range(times):
        assert client.post("/adapt/home/use", json={"kind": kind, "name": name}).status_code == 200


def _view(client):
    return client.post("/adapt/home/view", json=VIEW).json()


def test_use_reorders_widgets_and_decays(client, clock):
    assert _view(client) == {"order": VIEW["widgets"], "tab": None}
    _use(client, "widget", "capture", 2)
    assert _view(client)["order"] == VIEW["widgets"], "two opens are not a habit yet"
    _use(client, "widget", "capture", 2)
    assert _view(client)["order"] == ["capture", "recent", "pinned"]
    clock[0] = T0 + timedelta(days=120)
    assert _view(client)["order"] == VIEW["widgets"], "old use fades"


def test_a_moved_widget_keeps_its_place(client, clock):
    assert client.post("/adapt/home/lock", json={"name": "recent", "index": 0}).status_code == 200
    _use(client, "widget", "capture", 4)
    assert _view(client)["order"] == ["recent", "capture", "pinned"]
    client.post("/adapt/home/unlock-all")
    assert _view(client)["order"] == ["capture", "recent", "pinned"]


def test_the_starting_tab_needs_a_clear_lead(client, clock):
    _use(client, "tab", "graph", 4)
    assert _view(client)["tab"] == "graph"
    _use(client, "tab", "notes", 3)
    assert _view(client)["tab"] is None


def test_names_are_validated(client):
    assert client.post("/adapt/home/use", json={"kind": "note", "name": "x"}).status_code == 422
    assert client.post("/adapt/home/use", json={"kind": "tab", "name": "a b<"}).status_code == 422


def test_switch_off_learns_and_reorders_nothing(client, clock):
    _use(client, "widget", "capture", 4)
    client.put("/adapt/switch", json={"on": False})
    assert _view(client) == {"order": VIEW["widgets"], "tab": None}
    _use(client, "widget", "pinned", 9)
    client.put("/adapt/switch", json={"on": True})
    assert _view(client)["order"][0] == "capture"


def test_the_page_lists_removes_resets_and_undoes(client, clock):
    _use(client, "widget", "capture", 4)
    _use(client, "tab", "graph", 4)
    client.post("/adapt/home/lock", json={"name": "recent", "index": 0})

    def items():
        sources = client.get("/adapt").json()["sources"]
        return {i["id"]: i["text"] for s in sources if s["id"] == "home" for i in s["items"]}

    assert set(items()) == {"widget:capture", "tab", "lock:recent"}
    token = client.delete("/adapt/home/lock:recent").json()["undo"]
    assert "lock:recent" not in items()
    client.post(f"/adapt/undo/{token}")
    assert "lock:recent" in items()
    token = client.post("/adapt/home/reset").json()["undo"]
    assert items() == {}
    client.post(f"/adapt/undo/{token}")
    assert len(items()) == 3


def test_the_registry_and_store_are_wired():
    assert "home" in adapt.SOURCES and adapt_home.NAME == "home" and deps
    js = "".join((JS_DIR / f).read_text("utf-8") for f in ("dashboard.js", "dashboard-widgets.js"))
    for path in ("/adapt/home/use", "/adapt/home/view", "/adapt/home/lock", "/adapt/home/unlock-all"):
        assert path in js, path
