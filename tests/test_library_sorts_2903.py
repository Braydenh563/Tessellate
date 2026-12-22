"""L-ui-modernisation-2903: Recordings and Contacts sort like the other Library lists. The server sorts (the
recordings screen asks for one page of 500, so a sort in the page would be a sort of the newest 500 only)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tests._app_js import frontend_text, index_html_text
from tests._clock import pin_clock

NOW = datetime(2026, 12, 21, 10, 30)
WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 60


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _recording(client, monkeypatch, title, ms, age_days):
    pin_clock(monkeypatch, NOW - timedelta(days=age_days))
    rid = client.post("/recordings", json={"title": title, "mime": "audio/webm"}).json()["id"]
    client.post(f"/recordings/{rid}/chunk", files={"file": ("c.webm", WEBM, "audio/webm")}, data={"duration_ms": str(ms)})
    done = client.post(f"/recordings/{rid}/finish", json={"duration_ms": ms})
    assert done.status_code == 200


def test_recordings_sort_four_ways(client, monkeypatch):
    for title, ms, age in (("beta", 5000, 2), ("Alpha", 1000, 1), ("gamma", 9000, 3)):
        _recording(client, monkeypatch, title, ms, age)

    def names(sort, **more):
        got = client.get("/recordings", params={"sort": sort, **more})
        assert got.status_code == 200, got.text
        return [r["title"] for r in got.json()["recordings"]]

    assert names("newest") == ["Alpha", "beta", "gamma"]
    assert names("oldest") == ["gamma", "beta", "Alpha"]
    assert names("az") == ["Alpha", "beta", "gamma"]
    assert names("longest") == ["gamma", "beta", "Alpha"]
    assert names("az", limit=2, offset=2) == ["gamma"]
    assert names("longest", q="a", limit=1) == ["gamma"]
    refused = client.get("/recordings", params={"sort": "nope"})
    assert refused.status_code == 422


def test_contacts_sort_three_ways(client):
    ids = {name: client.post("/contacts", json={"name": name}).json()["id"] for name in ("Bo", "Ali", "Cy")}
    for name, day in (("Cy", 1), ("Bo", 9)):
        at = (NOW - timedelta(days=day)).isoformat()
        logged = client.post(f"/contacts/{ids[name]}/interactions", json={"at": at, "text": "call"})
        assert logged.status_code == 201

    def names(sort):
        return [c["name"] for c in client.get("/contacts", params={"sort": sort}).json()["contacts"]]

    assert names("az") == ["Ali", "Bo", "Cy"]
    assert names("za") == ["Cy", "Bo", "Ali"]
    #: Last contacted first; a contact never logged goes last, by name.
    assert names("recent") == ["Cy", "Bo", "Ali"]


@pytest.mark.parametrize("name,values", [
    ("recordings-sort", ("newest", "oldest", "az", "longest")),
    ("contacts-sort", ("az", "za", "recent")),
])
def test_the_dock_has_the_sort_and_the_list_asks_with_it(name, values):
    html = index_html_text()
    assert f'<select id="{name}"' in html
    select = html.split(f'<select id="{name}"')[1].split("</select>")[0]
    for value in values:
        assert f'value="{value}"' in select
    dock = html.split(f'<select id="{name}"')[0].rsplit('class="dock"', 1)[1]
    assert "dock-arrange" in dock
    js = frontend_text("meetings-recordings.js" if name.startswith("rec") else "contacts.js")
    assert f'"{name}"' in js and "&sort=" in js


def test_an_empty_zone_does_not_make_a_dock_tight():
    """With no contacts the dock's actions are 0px tall (New contact is the empty state's), and `dockTight` took
    that for the lowest zone: every other zone read as wrapped and the sort went into the ⋯ at 1440."""
    js = frontend_text("phone-dock-folding.js")
    block = js.split("function dockTight(dock) {")[1].split("\n  }\n")[0]
    assert "getBoundingClientRect()).filter((b) => b.height)" in block
