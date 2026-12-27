"""L-chat-292: "remind me about <step> friday" on a goal's step makes a reminder linked to the
step (a card that waits for Confirm, with an Undo), and ticking the reminder ticks the step.
A sentence that names no step stays the ordinary reminder."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from tessellate.ai import acts
from tessellate.core.database import GoalItem, Reminder
from tessellate.repo import goals
from tests._clock import pin_clock

NOW = datetime(2026, 12, 2, 9, 0)  # a Wednesday


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _plan(session, sentence: str) -> dict:
    return acts.preview(session, acts.parse(sentence, NOW))


def _seed(session):
    goal = goals.create(session, "Finish Tessellate", items=[{"text": "Fix the graph"}, {"text": "Record the demo"}])
    session.commit()
    return goal


def _step(session, goal, text: str):
    return next(i for i in goals.items_of(session, goal.id) if i.text == text)


def test_a_step_with_a_day_becomes_a_linked_reminder_card(session):
    goal = _seed(session)
    planned = _plan(session, "remind me about Fix the graph friday")
    step = planned["card"]["steps"][0]
    assert step["name"] == "edit_goals" and step["arguments"]["action"] == "remind", planned
    assert "Finish Tessellate" in planned["line"], planned
    assert not session.query(Reminder).count(), "nothing is written before Confirm"
    done = acts.run(session, planned["card"]["steps"])
    session.commit()
    assert done["ok"], done
    reminder = session.query(Reminder).one()
    assert reminder.text == "Fix the graph" and reminder.due_at.date() == datetime(2026, 12, 4).date()
    assert _step(session, goal, "Fix the graph").reminder_id == reminder.id


def test_undo_takes_the_reminder_and_the_link_back(session):
    goal = _seed(session)
    planned = _plan(session, "remind me about Fix the graph friday")
    done = acts.run(session, planned["card"]["steps"])
    session.commit()
    acts.run(session, done["undo"])
    session.commit()
    assert not session.query(Reminder).filter(Reminder.deleted_at.is_(None)).count()
    assert _step(session, goal, "Fix the graph").reminder_id is None


def test_a_sentence_naming_no_step_stays_the_ordinary_reminder(session):
    _seed(session)
    step = _plan(session, "remind me about the dentist friday")["card"]["steps"][0]
    assert step["name"] == "set_reminder", step


def test_ticking_the_reminder_ticks_the_step(client, session):
    goal = _seed(session)
    acts.run(session, _plan(session, "remind me about Fix the graph friday")["card"]["steps"])
    session.commit()
    reminder = session.query(Reminder).one()
    done = client.post(f"/reminders/{reminder.id}/complete")
    assert done.status_code == 200
    session.expire_all()
    assert _step(session, goal, "Fix the graph").done_at is not None
    assert _step(session, goal, "Record the demo").done_at is None


def test_a_done_step_is_not_linked_again(session):
    goal = _seed(session)
    goals.update_item(session, goal.id, _step(session, goal, "Fix the graph").id, done=True)
    session.commit()
    assert _plan(session, "remind me about Fix the graph friday")["card"]["steps"][0]["name"] == "set_reminder"


def test_the_item_row_keeps_a_reminder_column():
    assert "reminder_id" in GoalItem.__table__.columns


# --- the step's own acts carry its reminder, as a task's do (`routes_note_tasks`) ---


def _reminded(client, *steps: str) -> tuple[dict, int, int]:
    """A goal whose first step has a reminder; the goal, the step's id and the reminder's."""
    goal = client.post("/goals", json={"title": "Move house", "items": [{"text": s} for s in steps]}).json()
    step = goal["items"][0]["id"]
    made = client.post(f"/goals/{goal['id']}/items/{step}/remind", json={"due_at": "2026-12-04T09:00:00Z"})
    assert made.status_code == 201, made.text
    return goal, step, made.json()["id"]


def _shown(client, goal: dict, state: str = "open") -> dict:
    return next(g for g in client.get(f"/goals?state={state}").json()["goals"] if g["id"] == goal["id"])["items"][0]


def _open_reminders(client) -> list[int]:
    return [r["id"] for r in client.get("/reminders").json() if not r["done"]]


def test_a_step_says_when_its_reminder_is_due(client):
    goal, _step_id, reminder = _reminded(client, "Book the van")
    shown = _shown(client, goal)
    assert shown["reminder_id"] == reminder and shown["due_at"].startswith("2026-12-04T09:00:00"), shown


def test_ticking_the_step_finishes_its_reminder_and_unticking_opens_it(client):
    goal, step, reminder = _reminded(client, "Book the van")
    client.patch(f"/goals/{goal['id']}/items/{step}", json={"done": True})
    assert reminder not in _open_reminders(client)
    client.patch(f"/goals/{goal['id']}/items/{step}", json={"done": False})
    assert reminder in _open_reminders(client)


def test_reopening_the_reminder_reopens_the_step(client):
    goal, _step_id, reminder = _reminded(client, "Book the van")
    client.post(f"/reminders/{reminder}/complete")
    assert _shown(client, goal)["done"] is True
    client.put(f"/reminders/{reminder}", json={"done": False, "restore": True})
    assert _shown(client, goal)["done"] is False


def test_a_repeating_reminder_ends_with_its_step(client):
    """The step is done for good, so a reminder of it that comes every week has nothing left to say."""
    goal, step, reminder = _reminded(client, "Water the garden")
    client.put(f"/reminders/{reminder}", json={"recurring": "weekly"})
    client.patch(f"/goals/{goal['id']}/items/{step}", json={"done": True})
    assert reminder not in _open_reminders(client)


def test_renaming_the_step_renames_a_reminder_that_said_the_same(client):
    goal, step, reminder = _reminded(client, "Book the van")
    client.patch(f"/goals/{goal['id']}/items/{step}", json={"text": "Book the big van"})
    said = {r["id"]: r["text"] for r in client.get("/reminders").json()}
    assert said[reminder] == "Book the big van"
    client.put(f"/reminders/{reminder}", json={"text": "Ring the van people"})
    client.patch(f"/goals/{goal['id']}/items/{step}", json={"text": "Book a van"})
    said = {r["id"]: r["text"] for r in client.get("/reminders").json()}
    assert said[reminder] == "Ring the van people", "words the person gave the reminder are theirs"


def test_a_step_taken_off_takes_its_reminder_and_undo_brings_both_back(client):
    goal, step, reminder = _reminded(client, "Book the van", "Pack")
    gone = client.delete(f"/goals/{goal['id']}/items/{step}").json()
    assert reminder not in _open_reminders(client), "a step that is gone does not ring"
    back = client.post(f"/goals/{goal['id']}/items", json={k: gone[k] for k in ("id", "text", "done", "links", "reminder_id")})
    assert back.status_code == 201, back.text
    assert reminder in _open_reminders(client)
    assert _shown(client, goal)["reminder_id"] == reminder


def test_a_reminder_binned_by_hand_stays_binned_when_the_step_comes_back(client):
    goal, step, reminder = _reminded(client, "Book the van", "Pack")
    client.delete(f"/reminders/{reminder}")
    assert "reminder_id" not in _shown(client, goal)
    gone = client.delete(f"/goals/{goal['id']}/items/{step}").json()
    client.post(f"/goals/{goal['id']}/items", json={k: gone[k] for k in ("id", "text", "done", "links", "reminder_id")})
    assert reminder not in _open_reminders(client)


def test_reminding_a_step_twice_moves_its_one_reminder(client):
    goal, step, reminder = _reminded(client, "Book the van")
    again = client.post(f"/goals/{goal['id']}/items/{step}/remind", json={"due_at": "2026-12-05T10:00:00Z"}).json()
    assert again["id"] == reminder
    assert _shown(client, goal)["due_at"].startswith("2026-12-05T10:00:00")
    assert _open_reminders(client) == [reminder]


def test_a_deleted_goal_takes_its_steps_reminders_and_restore_brings_back_those_alone(client, monkeypatch):
    goal, _step_id, reminder = _reminded(client, "Book the van", "Pack")
    pack = goal["items"][1]["id"]
    by_hand = client.post(f"/goals/{goal['id']}/items/{pack}/remind", json={"due_at": "2026-12-05T09:00:00Z"}).json()["id"]
    client.delete(f"/reminders/{by_hand}")
    pin_clock(monkeypatch, NOW + timedelta(minutes=5))
    gone = client.delete(f"/goals/{goal['id']}").json()
    assert gone["reminders"] == 1 and _open_reminders(client) == []
    client.post(f"/bin/goal/{goal['id']}/restore")
    assert _open_reminders(client) == [reminder], "one binned by hand before stays there"
    assert _shown(client, goal)["reminder_id"] == reminder


def test_a_finished_goals_open_steps_stop_ringing_and_reopening_brings_them_back(client, monkeypatch):
    goal, _step_id, reminder = _reminded(client, "Book the van", "Pack")
    pack = goal["items"][1]["id"]
    ticked = client.post(f"/goals/{goal['id']}/items/{pack}/remind", json={"due_at": "2026-12-05T09:00:00Z"}).json()["id"]
    client.patch(f"/goals/{goal['id']}/items/{pack}", json={"done": True})
    pin_clock(monkeypatch, NOW + timedelta(minutes=5))
    shown = client.patch(f"/goals/{goal['id']}", json={"done": True}).json()
    assert _open_reminders(client) == [] and not shown["items"][0]["done"], "the step is still open, as it was left"
    client.patch(f"/goals/{goal['id']}", json={"done": True})
    client.patch(f"/goals/{goal['id']}", json={"done": False})
    assert _open_reminders(client) == [reminder] and _shown(client, goal)["reminder_id"] == reminder
    kept = client.get("/reminders?include_done=true").json()
    assert ticked in [row["id"] for row in kept], "a done one was never moved"


def test_a_goal_finished_then_deleted_and_restored_still_reopens_with_its_reminders(client, monkeypatch):
    goal, _step_id, reminder = _reminded(client, "Book the van")
    client.patch(f"/goals/{goal['id']}", json={"done": True})
    pin_clock(monkeypatch, NOW + timedelta(minutes=5))
    client.delete(f"/goals/{goal['id']}")
    client.post(f"/bin/goal/{goal['id']}/restore")
    assert _open_reminders(client) == []
    client.patch(f"/goals/{goal['id']}", json={"done": False})
    assert _open_reminders(client) == [reminder]
