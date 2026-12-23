"""Open goals' target days are rows on the Timeline (L-timeline-15).

A goal with a target day is "what is due then", like a reminder: a feed row of
kind `goal`, all day, placed on that day, with its progress. A goal marked
achieved, a goal with no target day and a list do not appear. Fixed clock, so
"a week ahead" is the same day on every run.
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _day(days: int) -> str:
    return (SUITE_NOW + timedelta(days=days)).date().isoformat()


def _goal(client, title, target="", kind="goal", steps=()):
    made = client.post("/goals", json={"title": title, "kind": kind, "target_date": target, "items": [{"text": s} for s in steps]})
    assert made.status_code in (200, 201), made.text
    return made.json()


def _goals(client, query=""):
    body = client.get(f"/timeline?{query}").json()
    return [row for row in body["rows"] if row["kind"] == "goal"], body


def test_an_open_goal_sits_on_its_target_day_with_its_progress(client):
    made = _goal(client, "Run a 10k", _day(7), steps=["Buy shoes", "Run 5k"])
    goal = made["id"]
    client.patch(f"/goals/{goal}/items/{made['items'][0]['id']}", json={"done": True})
    rows, body = _goals(client)
    assert [row["title"] for row in rows] == ["Run a 10k"]
    row = rows[0]
    assert row["at"][:10] == _day(7) and row["placed_by"] == "due" and row["all_day"] is True
    assert row["key"] == f"goal:{goal}" and row["progress"] == {"total": 2, "done": 1, "percent": 50}
    assert row["preview"] == "1 of 2 steps done"
    assert body["density"][_day(7)] == 1 and body["total"] == 1


def test_an_achieved_goal_a_goal_without_a_day_and_a_list_stay_off(client):
    done = _goal(client, "Finished", _day(3))["id"]
    client.patch(f"/goals/{done}", json={"done": True})
    _goal(client, "No day")
    _goal(client, "Packing", _day(4), kind="list")
    assert _goals(client)[0] == []


def test_the_kind_filter_and_the_window_apply(client):
    _goal(client, "Near", _day(2))
    _goal(client, "Far", _day(40))
    assert [r["title"] for r in _goals(client, "kind=goal")[0]] == ["Far", "Near"]
    assert _goals(client, "kind=note")[0] == []
    window = _goals(client, f"start={_day(0)}&end={_day(10)}")[0]
    assert [r["title"] for r in window] == ["Near"]
    assert client.get("/timeline?kind=goal").json()["kinds"] == ["goal"]


def test_on_this_day_leaves_a_goal_out_unless_it_is_an_earlier_year(client):
    _goal(client, "Anniversary", f"{SUITE_NOW.year - 1}-{_day(0)[5:]}")
    _goal(client, "Today", _day(0))
    names = [r["title"] for r in _goals(client, f"on={_day(0)[5:]}&days=0")[0]]
    assert names == ["Anniversary"]


def test_paging_never_repeats_or_drops_a_goal(client):
    for index in range(5):
        _goal(client, f"Goal {index}", _day(index + 1))
    seen, cursor = [], ""
    for _ in range(6):
        body = client.get(f"/timeline?kind=goal&limit=2{cursor}").json()
        seen += [row["title"] for row in body["rows"]]
        if not body["has_more"]:
            break
        cursor = f"&cursor={body['next_cursor']}"
    assert seen == [f"Goal {i}" for i in (4, 3, 2, 1, 0)]


def test_the_frontend_knows_the_goal_kind():
    """Source text: the chip list, the detail, the calendar glyph and open, and the old stored kind list are wired (the paint half is a browser check)."""
    from tests._app_js import frontend_text

    feed = frontend_text("timeline.js")
    assert '{ key: "goal", label: "Goals", glyph: thingIcon.glyph("goal") }' in feed and 'goal: "Goal"' in feed
    assert "TIMELINE_KINDS_GOALS_SEEN" in feed
    assert 'row.kind === "goal"' in frontend_text("timeline-detail.js")
    calendar = frontend_text("timeline-calendar.js")
    assert 'row.kind === "goal") return thingIcon("goal")' in calendar and '["reminder", "goal", "document"].includes(row.kind)) return openThing(row.kind, row.id)' in calendar
