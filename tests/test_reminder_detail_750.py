"""L-general-750 and 751: a reminder carries a description, a place, the people and an importance level.

By hand (the API), by a model (`set_reminder`) and by the composer's own reading, all to the same four fields,
and every act from chat still waits for Confirm.
"""

from __future__ import annotations

import json
from datetime import datetime

import pytest
from sqlalchemy import text

from tessellate.ai import reminder_detail
from tessellate.ai.tools import tool_write
from tessellate.core import clock, spacelock, vault
from tessellate.core.database import Reminder
from tests._clock import pin_clock
from tests._consent import confirmed
from tests._frozen_clock import freeze_reminder_clock
from tests.test_composer_route_688 import _ask
from tests.test_private_spaces import PASSWORD, _in, _space, _unlock

NOW = datetime(2026, 11, 4, 10, 5)
DETAIL = {"description": "bring the form", "location": "Main street clinic", "people": ["Sam", "Priya"], "importance": "critical"}


def _row(session, reminder_id):
    session.expire_all()
    return session.get(Reminder, reminder_id)


def test_the_api_stores_and_lists_the_four_fields(client, session):
    made = client.post("/reminders", json={"text": "Dentist", "due_at": "2099-01-01T09:00:00Z", **DETAIL})
    assert made.status_code in (200, 201), made.text
    for key, value in DETAIL.items():
        assert made.json()[key] == value
    listed = next(r for r in client.get("/reminders").json() if r["id"] == made.json()["id"])
    assert {k: listed[k] for k in DETAIL} == DETAIL


def test_a_plain_reminder_has_empty_detail_and_normal_importance(client):
    made = client.post("/reminders", json={"text": "Plain", "due_at": "2099-01-01T09:00:00Z"}).json()
    assert (made["description"], made["location"], made["people"], made["importance"]) == ("", "", [], "normal")


def test_an_edit_changes_them_and_a_bad_importance_is_refused(client):
    made = client.post("/reminders", json={"text": "Dentist", "due_at": "2099-01-01T09:00:00Z"}).json()
    done = client.put(f"/reminders/{made['id']}", json={"importance": "important", "location": "Home", "people": ["Ana"]})
    assert done.status_code == 200, done.text
    assert (done.json()["importance"], done.json()["location"], done.json()["people"]) == ("important", "Home", ["Ana"])
    refused = client.put(f"/reminders/{made['id']}", json={"importance": "urgent!!"})
    assert refused.status_code == 422


def test_the_calendar_file_carries_the_place_and_description(client):
    made = client.post("/reminders", json={"text": "Dentist", "due_at": "2099-01-01T09:00:00Z", **DETAIL}).json()
    ics = client.get(f"/reminders/{made['id']}/export.ics")
    assert ics.status_code == 200, ics.text
    assert "LOCATION:Main street clinic" in ics.text and "bring the form" in ics.text


def test_a_model_sets_the_same_fields_through_set_reminder(session):
    result = tool_write._set_reminder(session, {"text": "Dentist", "due_at": "2099-01-01T09:00", **DETAIL})
    row = _row(session, result["id"])
    assert (row.description, row.location, row.importance) == ("bring the form", "Main street clinic", "critical")
    assert json.loads(row.people) == ["Sam", "Priya"]


@pytest.fixture
def notebook(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


def test_the_composer_reads_the_same_fields_from_a_sentence_and_waits_for_confirm(client, session, notebook):
    waiting = _ask(client, "remind me to call the dentist tomorrow at 9am with Sam and Priya; location: Main street clinic; description: bring the form; mark it critical")
    assert "onfirm" in waiting["text"], waiting["text"]
    assert session.query(Reminder).count() == 0  # nothing is made before Confirm
    step = next(e for e in waiting["act"] if not e.get("done"))
    args = step["steps"][0]["arguments"] if "steps" in step else step["card"]["steps"][0]["arguments"]
    assert args["text"].lower().startswith("call the dentist") and "Sam" not in args["text"] and "location" not in args["text"]
    assert {k: args[k] for k in ("description", "location", "people", "importance")} == DETAIL
    confirmed(client, waiting)
    row = session.query(Reminder).one()
    assert (row.description, row.location, row.importance) == ("bring the form", "Main street clinic", "critical")


def test_both_paths_end_in_the_same_stored_fields(client, session, notebook):
    by_model = tool_write._set_reminder(session, {"text": "Ring the vet", "when": "tomorrow at 9am", **DETAIL})
    waiting = _ask(client, "remind me to call the dentist tomorrow at 9am with Sam and Priya; location: Main street clinic; description: bring the form; mark it critical")
    confirmed(client, waiting)
    session.expire_all()
    rows = {r.id: r for r in session.query(Reminder)}
    other = next(r for i, r in rows.items() if i != by_model["id"])
    model = rows[by_model["id"]]
    for field in ("description", "location", "people", "importance"):
        assert getattr(other, field) == getattr(model, field), field


@pytest.mark.parametrize(("said", "want"), [
    ("pay rent friday, mark it critical", {"importance": "critical"}),
    ("book the pool make it important", {"importance": "important"}),
    ("lunch with Ana Lopez and Tom", {"people": ["Ana Lopez", "Tom"]}),
    ("an important meeting", {}),
    ("fix the bug with Docker", {}),
    ("deploy with Kubernetes tomorrow", {}),
    ("call the dentist tomorrow 9am with Sam and Priya", {"people": ["Sam", "Priya"]}),
])
def test_the_reader_takes_only_what_is_said_outright(said, want):
    assert reminder_detail.split(said)[1] == want


def test_a_private_space_seals_the_four_fields_in_the_file_and_locks_them_when_closed(client, monkeypatch, session):
    freeze_reminder_clock(monkeypatch)
    spacelock.close_all()
    client.headers.update({"X-Auth-Token": client.post("/auth/setup", json={"password": PASSWORD}).json()["token"]})
    space = _space(client)
    _unlock(client)
    body = {"text": "Dentist", "due_at": "2026-12-01T09:00:00", "description": "Quillfeather canary 750",
            "location": "Quillfeather lane", "people": ["Quillfeather"], "importance": "critical"}
    made = client.post("/reminders", json=body, headers=_in(client, space))
    assert made.status_code in (200, 201), made.text
    raw = session.execute(text("SELECT description, location, people FROM reminders WHERE id = :i"), {"i": made.json()["id"]}).one()
    assert all(raw) and not any("Quillfeather" in value for value in raw)
    session.expire_all()
    vault.close()
    locked = session.get(Reminder, made.json()["id"])
    assert "Quillfeather" not in f"{locked.description}{locked.location}{locked.people}"


def test_the_confirm_card_says_the_fields_it_picked_up_and_a_bare_reminder_is_unchanged():
    """L-chat-1560: the card names the people, place and importance, so Confirm is not a blind yes."""
    from tessellate.ai.tools import tool_confirm

    say = tool_confirm._LABELS["set_reminder"]
    assert reminder_detail.clause({"people": ["Sam", "Priya"], "location": "Main street", "importance": "critical"}) == " (with Sam, Priya, at Main street, marked critical)"
    assert reminder_detail.clause({"text": "x", "importance": "normal"}) == ""
    assert "Sam" in say({"text": "call", "due_at": "2026-12-01T09:00", "people": ["Sam"]}, {})
