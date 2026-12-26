"""L-chat-307: Undo of deleting a goal or list puts back its term, repeat, period and past periods, on both
paths: the chat act's Undo (`edit_goals` make_*) and the Goals tab's (DELETE answers the goal, POST makes it again)."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import acts
from tessellate.repo import goal_repeat, goals
from tests._clock import pin_clock

WED = datetime(2026, 12, 2, 9, 0)
NEXT_WEEK = datetime(2026, 12, 9, 9, 0)


@pytest.fixture
def day(monkeypatch):
    def move(when: datetime) -> None:
        pin_clock(monkeypatch, when)

    move(WED)
    return move


def _routine(client, day) -> int:
    """A weekly list with one tick, rolled once so it has a past period."""
    made = client.post("/goals", json={"title": "Chores", "kind": "list", "repeat": "weekly", "items": [{"text": "Bins"}, {"text": "Hoover"}]}).json()
    r = client.patch(f"/goals/{made['id']}/items/{made['items'][0]['id']}", json={"done": True})
    assert r.status_code == 200, r.text
    day(NEXT_WEEK)
    assert client.get("/goals?state=all").status_code == 200  # the read rolls it
    return made["id"]


def _one(client, title):
    return next(g for g in client.get("/goals?state=all").json()["goals"] if g["title"] == title)


def test_the_tabs_delete_answers_the_history_and_period(client, day):
    gid = _routine(client, day)
    gone = client.delete(f"/goals/{gid}").json()
    assert gone["period_start"] == "2026-12-07" and len(gone["history"]) == 1 and gone["history"][0]["total"] == 2, gone


def test_the_tabs_undo_restores_term_repeat_period_and_history(client, day):
    gid = _routine(client, day)
    gone = client.delete(f"/goals/{gid}").json()
    body = {k: gone[k] for k in ("title", "kind", "target_date", "items", "term", "repeat", "period_start", "history")}
    r = client.post("/goals", json=body)
    assert r.status_code == 201, r.text
    back = _one(client, "Chores")
    assert back["repeat"] == "weekly" and back["period_start"] == "2026-12-07" and back["periods"] == 1, back
    hist = client.get(f"/goals/{back['id']}/history").json()["periods"]
    assert hist[0]["start"] == "2026-11-30" and hist[0]["done"] == 1 and hist[0]["total"] == 2, hist


def test_the_tabs_undo_keeps_a_goals_term_and_ticked_lines(client, day):
    made = client.post("/goals", json={"title": "Learn Greek", "term": "long", "items": [{"text": "Alphabet", "done": True}]}).json()
    gone = client.delete(f"/goals/{made['id']}").json()
    r = client.post("/goals", json={k: gone[k] for k in ("title", "kind", "target_date", "items", "term", "repeat", "period_start", "history")})
    assert r.status_code == 201, r.text
    back = _one(client, "Learn Greek")
    assert back["term"] == "long" and back["items"][0]["done"] is True, back


def test_the_chat_undo_of_a_delete_restores_everything(client, day, session):
    gid = _routine(client, day)
    session.expire_all()
    step = {"name": "edit_goals", "arguments": {"action": "delete", "goal": "Chores"}}
    done = acts.run(session, [step])
    session.commit()
    assert done["ok"] and done["undo"], done
    assert goals.find(session, gid) is None
    back = acts.run(session, done["undo"])
    session.commit()
    assert back["ok"], back
    goal = goals.find_by_words(session, "Chores")
    assert goal.repeat == "weekly" and goal.period_start == "2026-12-07", (goal.repeat, goal.period_start)
    assert [r["start"] for r in goal_repeat.history_of(goal)] == ["2026-11-30"]
    assert [(i.text, i.done_at is not None) for i in goals.items_of(session, goal.id)] == [("Bins", False), ("Hoover", False)]


def test_the_chat_undo_of_a_goal_keeps_its_term_and_ticks(session, day):
    goals.create(session, "Learn Greek", term="long", items=[{"text": "Alphabet", "done": True}, {"text": "Verbs"}])
    session.commit()
    done = acts.run(session, [{"name": "edit_goals", "arguments": {"action": "delete", "goal": "Learn Greek"}}])
    session.commit()
    back = acts.run(session, done["undo"])
    session.commit()
    assert back["ok"], back
    goal = goals.find_by_words(session, "Learn Greek")
    assert goal.term == "long"
    assert [(i.text, i.done_at is not None) for i in goals.items_of(session, goal.id)] == [("Alphabet", True), ("Verbs", False)]


def test_a_removed_step_comes_back_in_its_place(client):
    """Undo of a step's x: the same id, so the same place in the list (hunt-daily 1222)."""
    goal = client.post("/goals", json={"title": "Trip", "items": [{"text": "Book"}, {"text": "Pack"}, {"text": "Fly"}]}).json()
    pack = goal["items"][1]
    gone = client.delete(f"/goals/{goal['id']}/items/{pack['id']}").json()
    back = client.post(f"/goals/{goal['id']}/items", json=gone).json()
    assert [i["text"] for i in back["items"]] == ["Book", "Pack", "Fly"]
    #: An id in use is not taken over.
    again = client.post(f"/goals/{goal['id']}/items", json=gone).json()
    assert [i["text"] for i in again["items"]] == ["Book", "Pack", "Fly", "Pack"]
