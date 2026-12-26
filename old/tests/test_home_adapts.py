"""Home adapts (L-general-2323): widget order and the starting tab follow use; a moved widget keeps its place."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timedelta

import pytest

from tessellate.ai import adapt, adapt_home
from tessellate.api import routes_adapt, routes_usage
from tests._app_js import JS_DIR

T0 = datetime(2026, 12, 21, 9, 0)
VIEW = {"widgets": ["recent", "pinned", "capture"], "tabs": ["dashboard", "notes", "graph"]}


@pytest.fixture()
def clock(monkeypatch):
    now = [T0]
    monkeypatch.setattr(routes_adapt, "_now", lambda: now[0])
    monkeypatch.setattr(routes_usage, "_now", lambda: now[0])
    return now


def _use(client, kind, name, times):
    for _ in range(times):
        response = client.post("/usage", json={"features": [f"home:{kind}:{name}"]})
        assert response.status_code == 200


def _view(client, locked=()):
    query = {"widgets": ",".join(VIEW["widgets"]), "tabs": ",".join(VIEW["tabs"]), "locked": ",".join(locked)}
    return client.get("/adapt/home/view", params=query).json()


def _move(client, locked):
    """What the page saves after a move: the layout with the held names."""
    response = client.put("/preferences", json={"dashboard_layout": {"order": VIEW["widgets"], "locked": locked}})
    assert response.status_code == 200


def test_use_reorders_widgets_and_decays(client, clock):
    assert _view(client) == {"order": VIEW["widgets"], "tab": None}
    _use(client, "widget", "capture", 2)
    assert _view(client)["order"] == VIEW["widgets"], "two opens are not a habit yet"
    _use(client, "widget", "capture", 2)
    assert _view(client)["order"] == ["capture", "recent", "pinned"]
    clock[0] = T0 + timedelta(days=120)
    assert _view(client)["order"] == VIEW["widgets"], "old use fades"


def test_a_moved_widget_keeps_its_place(client, clock):
    _use(client, "widget", "capture", 4)
    assert _view(client, ["recent"])["order"] == ["recent", "capture", "pinned"]


def test_the_starting_tab_needs_a_clear_lead(client, clock):
    _use(client, "tab", "graph", 4)
    assert _view(client)["tab"] == "graph"
    _use(client, "tab", "notes", 3)
    assert _view(client)["tab"] is None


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
    _move(client, ["recent"])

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


def test_the_registry_and_page_are_wired():
    assert "home" in adapt.SOURCES and adapt_home.NAME == "home"
    js = "".join((JS_DIR / f).read_text("utf-8") for f in ("dash-home.js", "dashboard-widgets.js"))
    for text in ("/adapt/home/view", "home:widget:", "home:tab:", "dashLayout.home.lock("):
        assert text in js, text


def test_the_learned_tab_never_overrides_where_the_person_went():
    """A reload carries an address, and a first press of Dashboard after opening on Notes is a second visit."""
    js = (JS_DIR / "dash-home.js").read_text("utf-8")
    assert "tabHistory.fresh && tabHistory.stack.length < 2" in js
    assert "tabHistory.fresh = !routerBootHash;" in (JS_DIR / "router.js").read_text("utf-8")


def test_the_page_ranks_the_widgets_on_it_so_a_hidden_one_moves_nothing():
    """A hidden widget with a habit was ranked first, unseen, so the moved one beside it slid a place on a reload."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    probe = """
      const asked = [];
      const dashLayout = () => ({ order: ["art", "digest", "reminders", "stats"], hidden: ["stats"], locked: ["reminders"] });
      require("vm").runInNewContext(require("fs").readFileSync(process.argv[1], "utf8"), {
        dashLayout, URLSearchParams, console, usageCount() {}, tabHistory: { fresh: false, stack: [] },
        document: { querySelectorAll: () => [], addEventListener() {}, body: { dataset: {} } },
        apiJson: async (path) => (asked.push(path), { order: ["digest", "art", "reminders"], tab: null }),
      });
      dashLayout.home.load().then(() => console.log(JSON.stringify({
        widgets: new URL(asked[0], "http://x").searchParams.get("widgets"), shown: dashLayout.home.order(dashLayout().order),
        kept: dashLayout.home.order(["stats", "art", "digest", "reminders"]),
      })));
    """
    out = subprocess.run([node, "-e", probe, str(JS_DIR / "dash-home.js")], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got == {"widgets": "art,digest,reminders", "shown": ["digest", "art", "reminders", "stats"],
                   "kept": ["stats", "digest", "art", "reminders"]}  # a hidden one keeps its place for when it is added back
