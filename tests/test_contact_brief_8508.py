"""L-general-8508: the page on a person before you meet. What you owe them and they owe you, the last time, what is worth
raising and when you meet next, each read from the notes, events and log as they stand. The private notes rules hold: a
private or binned note lends nothing, and a locked contact says nothing."""

from __future__ import annotations

from datetime import datetime

import pytest

from tests._clock import pin_clock

NOW = datetime(2026, 12, 21, 10, 30)
NAME = "Beatriz Lemos"


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _post(client, path, body, status=(200, 201)):
    made = client.post(path, json=body)
    assert made.status_code in status, made.text
    return made.json()


def _contact(client, name=NAME, **extra):
    return _post(client, "/contacts", {"name": name, **extra})["id"]


def _note(client, text):
    return _post(client, "/entries", {"content": text})["id"]


def _meeting(client, when, **extra):
    return _post(client, "/meetings", {"title": "Portuguese", "when": when, "attendees": [NAME], **extra})["id"]


def _brief(client, contact_id):
    return client.get(f"/contacts/{contact_id}").json()["brief"]


def _raised(client, contact_id):
    return [row["text"] for row in _brief(client, contact_id)["raise"]]


def test_nobody_known_yet_has_an_empty_brief(client):
    brief = _brief(client, _contact(client))
    assert brief["next"] is None and brief["last"] is None
    assert brief["owe"] == brief["owed"] == brief["raise"] == brief["lately"] == []


def test_the_next_meeting_is_the_soonest_one_ahead(client):
    who = _contact(client)
    for day, text in ((28, "Later lesson"), (23, "Next lesson"), (22, "Dentist")):
        people = [] if text == "Dentist" else [NAME]
        _post(client, "/reminders", {"text": text, "due_at": f"2026-12-{day}T18:00:00Z", "kind": "event", "people": people, "location": "Room 2"})
    following = _brief(client, who)["next"]
    assert (following["text"], following["location"], following["kind"]) == ("Next lesson", "Room 2", "event")


def test_a_meeting_note_ahead_is_the_next_meeting(client):
    who = _contact(client)
    note = _meeting(client, "2026-12-22T09:00")
    following = _brief(client, who)["next"]
    assert (following["kind"], following["id"], following["at"]) == ("meeting", note, "2026-12-22T09:00")


def test_what_is_owed_reads_promises_reminders_and_open_actions(client):
    who = _contact(client)
    _note(client, "# Lesson plan\n\nBeatriz Lemos will lend me the red grammar book.")
    _post(client, "/reminders", {"text": "Send the train times", "due_at": "2026-12-24T09:00:00Z", "people": [NAME]})
    note = _meeting(client, "2026-12-14T18:00")
    for line in ("- [ ] Book the room @Beatriz", "- [ ] Print the worksheet", "- [ ] Water the plants @Sam"):
        _post(client, f"/entries/{note}/meeting/append", {"section": "Action items", "lines": [line]})
    brief = _brief(client, who)
    assert {row["kind"]: row["text"] for row in brief["owe"]} == {"reminder": "Send the train times", "action": "Print the worksheet"}
    assert sorted(row["text"] for row in brief["owed"]) == ["Book the room", "Lend me the red grammar book"]


def test_a_thing_done_is_owed_no_longer(client):
    who = _contact(client)
    note = _meeting(client, "2026-12-14T18:00")
    _post(client, f"/entries/{note}/meeting/append", {"section": "Action items", "lines": ["- [ ] Print the worksheet"]})
    row = _brief(client, who)["owe"][0]
    _post(client, f"/note-tasks/{row['entry_id']}/tick", {"line": row["line"], "text": row["raw"], "done": True})
    assert _brief(client, who)["owe"] == []


def test_the_last_time_says_what_was_decided(client):
    who = _contact(client)
    note = _meeting(client, "2026-12-14T18:00", notes="We did the subjunctive.")
    _post(client, f"/entries/{note}/meeting/append", {"section": "Decisions", "lines": ["- Lessons move to six"]})
    last = _brief(client, who)["last"]
    assert (last["kind"], last["id"], last["title"], last["at"]) == ("meeting", note, "Portuguese", "2026-12-14T18:00")
    assert last["decided"] == ["Lessons move to six"]
    assert last["said"] == "We did the subjunctive."


def test_the_last_time_is_the_newest_of_a_meeting_an_event_and_a_logged_line(client):
    who = _contact(client)
    _meeting(client, "2026-12-10T18:00")
    _post(client, f"/contacts/{who}/interactions", {"at": "2026-12-18T12:00:00Z", "text": "Called about the room."})
    last = _brief(client, who)["last"]
    assert (last["kind"], last["said"]) == ("log", "Called about the room.")


@pytest.mark.parametrize(
    ("note", "found"),
    [
        ("Ask Beatriz Lemos about the menu.", ["Ask Beatriz Lemos about the menu."]),
        ("# Trip\n\nBeatriz Lemos knows Porto.\n\nI must ask Beatriz about the bridge. It rained.", ["I must ask Beatriz about the bridge."]),
        ("# Trip\n\n- [ ] Talk to @Beatriz Lemos about dates\n- [x] Ask Beatriz Lemos about trains", ["Talk to Beatriz Lemos about dates"]),
        ("# Questions for Beatriz Lemos\n\n- May or June?\n- The red book", ["May or June?", "The red book"]),
        ("Is Beatriz Lemos free in May?", ["Is Beatriz Lemos free in May?"]),
        ("I asked Beatriz Lemos about the menu.", []),
        ("Sam will ask Beatriz Lemos about it.", []),
        ("Beatriz Lemos has an aunt in Foz.", []),
        ("# Task\n\nBeatriz Lemos called.\n\nTask Beatriz\n\nAsk Beatrizette.", []),
    ],
)
def test_worth_raising(client, note, found):
    who = _contact(client)
    _note(client, note)
    assert _raised(client, who) == found


def test_what_was_on_an_agenda_already_is_not_raised_again(client):
    who = _contact(client)
    _note(client, "# Questions for Beatriz Lemos\n\n- May or June?\n- The red book")
    _meeting(client, "2026-12-20T18:00", agenda=["May or June?"])
    assert _raised(client, who) == ["The red book"]


def test_a_private_or_binned_note_lends_nothing(client):
    who = _contact(client)
    _note(client, "# Plan\n\nBeatriz Lemos came.")
    asked = _note(client, "Ask Beatriz Lemos about the surprise party.")
    met = _meeting(client, "2026-12-14T18:00")
    for note in (asked, met):
        client.delete(f"/entries/{note}")
    brief = _brief(client, who)
    assert brief["raise"] == [] and brief["last"] is None


def test_a_point_of_your_own_is_kept_in_a_note_and_taken_off_again(client):
    who = _contact(client)
    first = _post(client, f"/contacts/{who}/raise", {"text": "The spring dates"})
    again = _post(client, f"/contacts/{who}/raise", {"text": "Who has the key?"})
    assert first["entry_id"] == again["entry_id"] and first["created"] and not again["created"]
    assert _raised(client, who) == ["The spring dates", "Who has the key?"]
    for text in ("Who has the key?", "The spring dates"):
        gone = client.request("DELETE", f"/contacts/{who}/raise", json={"text": text, "entry_id": first["entry_id"]})
        assert gone.status_code == 200, gone.text
    assert _raised(client, who) == []
    gone = client.get(f"/entries/{first['entry_id']}")
    assert gone.status_code == 404 or gone.json().get("is_deleted")


def test_a_passage_shows_the_words_not_the_marks(client):
    """A meeting's property block and headings were printed on the page as "--- type: Meeting ... ## Agenda 1."."""
    who = _contact(client)
    _meeting(client, "2026-12-14T18:00", agenda=["Verbs"], notes="Beatriz Lemos was early.")
    row = client.get(f"/contacts/{who}").json()["named_in"][0]
    assert row["passage"] and not any(mark in row["passage"] for mark in ("---", "type:", "##", "# "))


def test_a_meeting_is_dated_by_when_it_was_held(client):
    who = _contact(client)
    _meeting(client, "2026-12-14T18:00")
    page = client.get(f"/contacts/{who}").json()
    assert page["named_in"][0]["held"] == "2026-12-14T18:00"


def test_a_task_with_nobodys_name_in_a_full_room_is_not_owed_to_one(client):
    """In a room of several, a task with nobody's name is not owed to one of them."""
    who = _contact(client)
    note = _post(client, "/meetings", {"title": "Board", "when": "2026-12-14T18:00", "attendees": [NAME, "Sam Oak", "Priya Rao"]})["id"]
    _post(client, f"/entries/{note}/meeting/append", {"section": "Action items", "lines": ["- [ ] Print the minutes"]})
    brief = _brief(client, who)
    assert brief["owe"] == [] and brief["last"]["left"] == ["Print the minutes"]


def test_a_private_contact_is_never_named_in_a_note(client, unlocked_vault):
    who = _contact(client)
    _post(client, f"/contacts/{who}/privacy", {"private": True})
    refused = client.post(f"/contacts/{who}/raise", json={"text": "The spring dates"})
    assert refused.status_code == 422, refused.text
    notes = client.get("/entries").json()
    assert notes == []


def test_every_moment_of_the_brief_is_one_a_browser_reads(client, session):
    """A stored reminder comes back with its offset: a "Z" put after one made a date no browser reads."""
    who = _contact(client)
    for text, due, kind in (("Lunch", "2026-12-30T12:00", "event"), ("Tea", "2026-12-01T12:00", "event"), ("Send it", "2026-12-23T12:00", "reminder")):
        _post(client, "/reminders", {"text": text, "due_at": due, "kind": kind, "people": [NAME]})
    session.expire_all()
    brief = _brief(client, who)
    moments = [brief["next"]["at"], brief["last"]["at"], brief["owe"][0]["due"]]
    for at in moments:
        assert not at.endswith("+00:00Z") and datetime.fromisoformat(at)


def _with(client, reminder):
    return client.get(f"/reminders/{reminder}/brief/contacts").json()["contacts"]


@pytest.mark.parametrize(
    ("text", "people"),
    [("Lunch", [NAME]), ("Lunch with @Beatriz Lemos", []), ("Meet Beatriz Lemos at the harbour", []), ("Lunch with @Beatriz Lemos", [NAME])],
)
def test_an_event_knows_whose_page_to_read_before_it(client, text, people):
    who = _contact(client)
    _contact(client, "Ada Whitlow")
    made = _post(client, "/reminders", {"text": text, "due_at": "2026-12-30T12:00", "kind": "event", "people": people})
    assert _with(client, made["id"]) == [{"id": who, "name": NAME}]


def test_an_event_never_names_a_private_contact(client, unlocked_vault):
    who = _contact(client)
    made = _post(client, "/reminders", {"text": "Lunch with Beatriz Lemos", "due_at": "2026-12-30T12:00", "kind": "event", "people": [NAME]})
    _post(client, f"/contacts/{who}/privacy", {"private": True})
    named = _with(client, made["id"])
    assert named == []


def test_a_meeting_that_says_only_their_first_name_is_theirs_unless_two_share_it(client):
    who = _contact(client)
    met = _meeting(client, "2026-12-14T18:00", attendees=["Beatriz"])
    assert _brief(client, who)["last"]["id"] == met
    other = _contact(client, "Beatriz Souto")
    assert _brief(client, who)["last"] is None and _brief(client, other)["last"] is None


def test_a_meetings_own_reminder_knows_everybody_coming(client):
    who = _contact(client)
    met = _meeting(client, "2026-12-23T18:00", attendees=["Beatriz", "Sam Oak"])
    reminder = _post(client, f"/entries/{met}/meeting/remind-start", {})["id"]
    assert _with(client, reminder) == [{"id": who, "name": NAME}]


def test_an_action_item_with_their_name_is_said_once_with_its_day_and_done_ticks_the_note(client):
    who = _contact(client)
    note = _meeting(client, "2026-12-14T18:00")
    _post(client, f"/entries/{note}/meeting/append", {"section": "Action items", "lines": ["- [ ] Send the plan @Beatriz by Friday"]})
    [row] = _brief(client, who)["owed"]
    assert (row["text"], row["due"]) == ("Send the plan", "2026-12-25")
    _post(client, f"/promises/{row['id']}", {"state": "done"})
    assert _brief(client, who)["owed"] == []
    kept = client.get(f"/entries/{note}").json()["content"]
    assert "- [x] Send the plan" in kept
    _post(client, f"/promises/{row['id']}", {"state": "open"})
    kept = client.get(f"/entries/{note}").json()["content"]
    assert "- [ ] Send the plan" in kept
