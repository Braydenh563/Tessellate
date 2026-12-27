"""L-general-8508: the page on a person before you meet. What you owe them and they owe you, the last time, what is worth
raising and when you meet next, each read from the notes, events and log as they stand. The private notes rules hold: a
private or binned note lends nothing, and a locked contact says nothing."""

from __future__ import annotations

import itertools
from datetime import datetime, timedelta

import pytest
from sqlalchemy import event

from tessellate.core.database import Contact, Entry, impersonate_workspace
from tessellate.entry import points_kept
from tests._clock import pin_clock
from tests.test_sync_media_1223 import every
from tests.test_sync_people_1223 import person
from tests.test_sync_segments import pair  # noqa: F401

NOW = datetime(2026, 12, 21, 10, 30)
NAME = "Beatriz Lemos"


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    """The day stands still, but no two contacts are added in one microsecond, as none are in use."""
    pin_clock(monkeypatch, NOW)
    after = itertools.count(1)

    def added(_mapper, _connection, contact):
        contact.created_at = contact.created_at or NOW + timedelta(microseconds=next(after))

    event.listen(Contact, "before_insert", added)
    yield
    event.remove(Contact, "before_insert", added)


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
    assert first["entry_id"] == again["entry_id"] and first["added"] and again["added"]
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


# ---- a point is kept, seen and taken off by whose it is, not by how it is spelled ---------------------------------


def _raise(client, contact_id, text, **where):
    return _post(client, f"/contacts/{contact_id}/raise", {"text": text, **where})


def _take_off(client, contact_id, point, text=None):
    return client.request("DELETE", f"/contacts/{contact_id}/raise", json={"text": text or point["text"], "entry_id": point["entry_id"]})


def test_every_new_point_says_it_was_added_and_one_there_already_is_not_written_twice(client):
    who = _contact(client)
    assert [_raise(client, who, text)["added"] for text in ("The spring dates", "Who has the key?", "the spring dates!")] == [True, True, False]
    assert _raised(client, who) == ["The spring dates", "Who has the key?"]


def test_a_point_that_was_on_an_agenda_can_be_raised_again(client):
    who = _contact(client)
    _raise(client, who, "The spring dates")
    _meeting(client, "2026-12-14T18:00", agenda=["The spring dates"])
    assert _raised(client, who) == []
    assert _raise(client, who, "The spring dates")["added"]
    assert _raised(client, who) == ["The spring dates"]


def test_two_people_of_one_name_each_keep_their_own_points(client):
    one, two = _contact(client, "Sam Lee"), _contact(client, "Sam Lee")
    first, second = _raise(client, one, "The spring dates"), _raise(client, two, "Who has the key?")
    assert first["entry_id"] != second["entry_id"]
    assert _raise(client, one, "The invoice")["entry_id"] == first["entry_id"]
    assert (_raised(client, one), _raised(client, two)) == (["The spring dates", "The invoice"], ["Who has the key?"])
    assert _take_off(client, two, second).status_code == 200
    assert (_raised(client, one), _raised(client, two)) == (["The spring dates", "The invoice"], [])


def test_a_renamed_contact_keeps_their_points_and_the_note_takes_the_new_name(client):
    other, who = _contact(client, "Sam Lee"), _contact(client, "Sam Lee")
    kept = _raise(client, who, "The spring dates")
    client.patch(f"/contacts/{who}", json={"name": "Robin Vale"})
    assert (_raised(client, who), _raised(client, other)) == (["The spring dates"], [])
    more = _raise(client, who, "Who has the key?")
    assert more["entry_id"] == kept["entry_id"] and more["title"] == "To raise with Robin Vale"
    answer = client.get(f"/entries/{kept['entry_id']}")
    assert "# To raise with Robin Vale" in answer.json()["content"]
    assert _take_off(client, who, kept).status_code == 200


def test_a_joined_contacts_points_come_with_them(client):
    keep, gone = _contact(client, "Sam Lee"), _contact(client, "Sam Leigh")
    kept = _raise(client, gone, "The spring dates")
    _post(client, f"/contacts/{keep}/join", {"other_id": gone})
    assert _raised(client, keep) == ["The spring dates"]
    assert _take_off(client, keep, kept).status_code == 200
    assert _raised(client, keep) == []


@pytest.mark.parametrize("text", ["Read [the plan](https://example.com/plan) with them", "Whether " + "the long story of the boat " * 14 + "is true", "Say **thanks** @Beatriz"])
def test_a_point_is_taken_off_by_the_words_the_page_shows_and_comes_back_as_it_was(client, text):
    who = _contact(client)
    _raise(client, who, "The spring dates")
    added = _raise(client, who, text.strip())
    shown = _raised(client, who)[1]
    gone = _take_off(client, who, added, shown)
    assert gone.status_code == 200, gone.text
    assert gone.json()["text"] == text.strip()
    assert _raised(client, who) == ["The spring dates"]
    _raise(client, who, "Who has the key?")
    _post(client, f"/contacts/{who}/raise", {"text": gone.json()["text"], "line": gone.json()["line"]})
    assert _raised(client, who) == ["The spring dates", shown, "Who has the key?"]


def test_an_event_ticked_before_its_end_is_the_last_time(client):
    who = _contact(client)
    made = _post(client, "/reminders", {"text": "Coffee", "due_at": "2026-12-21T10:15:00Z", "end_at": "2026-12-21T11:15:00Z", "kind": "event", "people": [NAME]})
    assert _brief(client, who)["next"]["text"] == "Coffee"
    client.put(f"/reminders/{made['id']}", json={"done": True})
    brief = _brief(client, who)
    assert brief["next"] is None and brief["last"]["title"] == "Coffee"


# ---- a first name two people have ------------------------------------------------------------------------------


def _two_sams(client):
    lee, price = _contact(client, "Sam Lee"), _contact(client, "Sam Price")
    return lee, price


def test_an_action_for_a_first_name_two_people_have_is_nobodys_until_the_full_name_says_so(client):
    lee, price = _two_sams(client)
    note = _meeting(client, "2026-12-14T18:00", attendees=["Sam Lee", "Sam Price"])
    content = client.get(f"/entries/{note}").json()["content"]
    client.put(f"/entries/{note}", json={"content": f"{content.rstrip()}\n\n- [ ] Send the deck @Sam\n- [ ] Book the hall @Sam Price\n"})
    said = {who: [row["text"] for row in _brief(client, who)["owe"] + _brief(client, who)["owed"]] for who in (lee, price)}
    assert not any("deck" in text for rows in said.values() for text in rows), said
    assert not any("hall" in text for text in said[lee]) and any("hall" in text for text in said[price]), said


@pytest.mark.parametrize(
    "note, whose",
    [
        ("Lunch with Sam Lee and Sam Price. Ask Sam Price about the unpaid invoice.", "price"),
        ("Lunch with Sam Lee and Sam Price. Ask Sam about the unpaid invoice.", ""),
        ("# Questions for Sam\n\nSam Lee, Sam Price\n\n- The unpaid invoice", ""),
        ("# Questions for Sam Price\n\nNot Sam Lee.\n\n- The unpaid invoice", "price"),
    ],
)
def test_what_is_raised_with_a_first_name_two_people_have(client, note, whose):
    lee, price = _two_sams(client)
    _note(client, note)
    raised = {"lee": _raised(client, lee), "price": _raised(client, price)}
    assert {name for name, rows in raised.items() if rows} == ({whose} if whose else set()), raised


def test_a_contact_with_one_name_is_who_that_name_says(client):
    sam, lee = _contact(client, "Sam"), _contact(client, "Sam Lee")
    _note(client, "Lunch with @Sam and Sam Lee. Ask Sam about the unpaid invoice.")
    assert (_raised(client, sam), _raised(client, lee)) == (["Ask Sam about the unpaid invoice."], [])


def test_a_first_name_before_a_strangers_surname_is_not_the_one_contact_of_that_name(client):
    who = _contact(client, "Sam Lee")
    _note(client, "Lunch with Sam Lee. Ask Sam Price about the unpaid invoice. Ask Sam I guess about the boat.")
    assert _raised(client, who) == ["Ask Sam I guess about the boat."]


# ---- a meeting that is on now ----------------------------------------------------------------------------------


@pytest.mark.parametrize("began, still", [("10:30", True), ("09:45", True), ("09:00", False)])
def test_a_meeting_is_the_next_one_until_it_ends(client, began, still):
    who = _contact(client)
    note = _meeting(client, f"2026-12-21T{began}")
    brief = _brief(client, who)
    assert (brief["next"] or {}).get("id") == (note if still else None)
    assert (brief["last"] or {}).get("id") == (None if still else note)
    assert not still or brief["next"]["on"]


def test_an_event_is_the_next_one_until_its_end(client):
    who = _contact(client)
    _post(client, "/reminders", {"text": "Away day", "due_at": "2026-12-21T08:00:00Z", "end_at": "2026-12-21T17:00:00Z", "kind": "event", "people": [NAME]})
    brief = _brief(client, who)
    assert brief["next"]["text"] == "Away day" and brief["next"]["on"] and brief["last"] is None


# ---- a reminder says whose turn it is --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, side",
    [
        (f"{NAME} to pay me back", "owed"),
        ("Beatriz to send the deck", "owed"),
        ("Get the drill back from Beatriz", "owed"),
        ("Pay Beatriz back", "owe"),
        ("Call Beatriz", "owe"),
        ("Devon to send Beatriz the plans", ""),
    ],
)
def test_a_reminder_is_owed_the_way_it_says(client, text, side):
    who = _contact(client)
    _contact(client, "Devon Ashby")
    _post(client, "/reminders", {"text": text, "due_at": "2026-12-23T18:00:00Z", "people": [NAME]})
    brief = _brief(client, who)
    assert {name for name in ("owe", "owed") if text in [row["text"] for row in brief[name]]} == ({side} if side else set()), brief


# ---- whose the points are, by the contact's number (second review) ------------------------------------------------


def _content(client, entry_id):
    return client.get(f"/entries/{entry_id}").json()["content"]


def _part(client, keep, joined):
    return _post(client, f"/contacts/{keep}/part", joined["joined"])


def test_a_private_contacts_points_are_never_shown_for_somebody_of_the_same_name(client, unlocked_vault):
    private, other = _contact(client, "Sam Lee"), _contact(client, "Sam Lee")
    kept = _raise(client, private, "The surprise party")
    _post(client, f"/contacts/{private}/privacy", {"private": True})
    assert _raised(client, other) == []
    #: The note the app named after them goes private with them, and comes back with them.
    answer = client.get(f"/entries/{kept['entry_id']}")
    assert answer.json()["is_private"] is True
    _post(client, f"/contacts/{private}/privacy", {"private": False})
    assert (_raised(client, private), _raised(client, other)) == (["The surprise party"], [])
    assert "private with" not in _content(client, kept["entry_id"])


def test_a_points_note_made_private_by_hand_stays_so_when_the_contact_is_made_ordinary(client, unlocked_vault):
    who = _contact(client, "Sam Lee")
    kept = _raise(client, who, "The surprise party")
    answer = client.post(f"/entries/{kept['entry_id']}/privacy", json={"private": True})
    assert answer.status_code == 200
    for private in (True, False):
        _post(client, f"/contacts/{who}/privacy", {"private": private})
    answer = client.get(f"/entries/{kept['entry_id']}")
    assert answer.json()["is_private"] is True


def test_a_contact_renamed_while_private_has_their_points_when_ordinary_again(client, unlocked_vault):
    who = _contact(client, "Sam Lee")
    kept = _raise(client, who, "The spring dates")
    _post(client, f"/contacts/{who}/privacy", {"private": True})
    answer = client.patch(f"/contacts/{who}", json={"name": "Robin Vale"})
    assert answer.status_code == 200
    _post(client, f"/contacts/{who}/privacy", {"private": False})
    assert _raised(client, who) == ["The spring dates"]
    assert "# To raise with Robin Vale" in _content(client, kept["entry_id"])


def test_a_contact_moved_to_another_space_takes_their_points_along(client):
    who = _contact(client, "Sam Lee")
    _raise(client, who, "The spring dates")
    space = _post(client, "/spaces", {"name": "Allotment"})["id"]
    _post(client, f"/spaces/{space}/move", {"kind": "contact", "ids": [who]})
    there = client.get(f"/contacts/{who}", headers={"X-Workspace-ID": space}).json()
    assert [row["text"] for row in there["brief"]["raise"]] == ["The spring dates"]


def test_a_contact_moved_into_a_private_space_takes_their_points_along(client):
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": "correct horse"}).json()["token"]
    who, other = _contact(client, "Sam Lee"), _contact(client, "Sam Lee")
    _raise(client, who, "The surprise party")
    space = _post(client, "/spaces", {"name": "Shed", "is_private": True})["id"]
    _post(client, "/private-spaces/unlock", {"secret": "correct horse"})
    _post(client, f"/spaces/{space}/move", {"kind": "contact", "ids": [who]})
    assert _raised(client, other) == []
    _post(client, "/private-spaces/lock", {})
    answer = client.get("/entries")
    assert "surprise party" not in answer.text
    _post(client, "/private-spaces/unlock", {"secret": "correct horse"})
    moved = client.post("/spaces/default/move", json={"kind": "contact", "ids": [who], "keep_private": False}, headers={"X-Workspace-ID": space})
    assert moved.json()["moved"] == 1
    assert (_raised(client, who), _raised(client, other)) == (["The surprise party"], [])


@pytest.mark.parametrize("for_good", [False, True])
def test_a_deleted_contacts_points_go_to_nobody_else_of_that_name(client, for_good):
    one, other = _contact(client, "Sam Lee"), _contact(client, "Sam Lee")
    _raise(client, one, "The spring dates")
    client.delete(f"/contacts/{one}")
    if for_good:
        answer = client.delete(f"/contacts/{one}/purge")
        assert answer.status_code == 200
    assert _raised(client, other) == []
    assert _raised(client, _contact(client, "Sam Lee")) == []


def test_a_join_brings_the_points_to_the_one_kept_and_to_nobody_else(client):
    third, keep, gone = (_contact(client, "Sam Lee") for _ in range(3))
    _raise(client, gone, "The spring dates")
    joined = _post(client, f"/contacts/{keep}/join", {"other_id": gone})
    assert (_raised(client, keep), _raised(client, third)) == (["The spring dates"], [])
    _part(client, keep, joined)
    assert (_raised(client, keep), _raised(client, third), _raised(client, gone)) == ([], [], ["The spring dates"])


def test_a_joined_contacts_points_stay_when_the_one_kept_is_renamed_and_the_old_name_is_used_again(client):
    keep, gone = _contact(client), _contact(client, "Bee")
    _raise(client, gone, "The spring dates")
    _post(client, f"/contacts/{keep}/join", {"other_id": gone})
    client.patch(f"/contacts/{keep}", json={"name": "Beatriz Vale"})
    assert _raised(client, _contact(client, "Bee")) == []
    assert _raised(client, keep) == ["The spring dates"]


def test_undo_of_a_join_leaves_each_their_own_points_with_one_added_in_between(client):
    keep, gone = _contact(client, "Sam Lee"), _contact(client, "Sam Leigh")
    _raise(client, gone, "The spring dates")
    joined = _post(client, f"/contacts/{keep}/join", {"other_id": gone})
    _raise(client, keep, "Who has the key?")
    assert sorted(_raised(client, keep)) == ["The spring dates", "Who has the key?"]
    _part(client, keep, joined)
    assert (_raised(client, keep), _raised(client, gone)) == (["Who has the key?"], ["The spring dates"])


def test_two_joins_in_a_row_part_one_at_a_time(client):
    one, two, three = (_contact(client, name) for name in ("Sam Lee", "Sam Leigh", "Sam Lea"))
    _raise(client, three, "The spring dates")
    first = _post(client, f"/contacts/{two}/join", {"other_id": three})
    second = _post(client, f"/contacts/{one}/join", {"other_id": two})
    assert _raised(client, one) == ["The spring dates"]
    _part(client, one, second)
    assert (_raised(client, one), _raised(client, two)) == ([], ["The spring dates"])
    _part(client, two, first)
    assert (_raised(client, two), _raised(client, three)) == ([], ["The spring dates"])


def _write(client, entry_id, content):
    answer = client.put(f"/entries/{entry_id}", json={"content": content})
    assert answer.status_code == 200


def test_a_point_left_in_a_note_without_its_title_is_never_binned_with_another(client):
    who = _contact(client)
    first = _raise(client, who, "one")
    _raise(client, who, "two")
    _write(client, first["entry_id"], _content(client, first["entry_id"]).replace(f"# To raise with {NAME}\n", ""))
    assert _take_off(client, who, first).json()["deleted"] is False
    assert _raised(client, who) == ["two"]


def test_the_last_point_leaves_a_note_with_words_of_your_own(client):
    who = _contact(client)
    first = _raise(client, who, "one")
    _write(client, first["entry_id"], _content(client, first["entry_id"]).replace(f"# To raise with {NAME}", "# Sunday lunch"))
    assert _take_off(client, who, first).json()["deleted"] is False
    assert "# Sunday lunch" in _content(client, first["entry_id"])


def test_the_last_point_put_back_is_in_the_same_note(client):
    who = _contact(client)
    first = _raise(client, who, "one")
    gone = _take_off(client, who, first).json()
    assert gone["deleted"] is True and _raised(client, who) == []
    back = _post(client, f"/contacts/{who}/raise", {"text": gone["text"], "line": gone["line"], "entry_id": gone["entry_id"]})
    assert back["entry_id"] == first["entry_id"] and back["added"] is True
    assert _raised(client, who) == ["one"]


# ---- the third review: the bin, notes hidden by hand, Undo after a join, and a paired computer ------------------


def _hide(client, entry_id, private=True):
    answer = client.post(f"/entries/{entry_id}/privacy", json={"private": private})
    assert answer.status_code == 200


def _stored(session, entry_id):
    session.expire_all()
    return session.get(Entry, entry_id)


def test_a_binned_points_note_goes_private_with_its_person_and_comes_back_so(client, session, unlocked_vault):
    who = _contact(client, "Sam Lee")
    kept = _raise(client, who, "The surprise party")
    assert _take_off(client, who, kept).json()["deleted"] is True
    _post(client, f"/contacts/{who}/privacy", {"private": True})
    note = _stored(session, kept["entry_id"])
    assert note.is_private and "surprise party" not in note.content and "Sam Lee" not in note.content
    _post(client, f"/bin/note/{kept['entry_id']}/restore", {})
    assert _stored(session, kept["entry_id"]).is_private
    _post(client, f"/contacts/{who}/privacy", {"private": False})
    assert _raised(client, who) == ["The surprise party"]


def test_a_note_still_in_the_bin_is_ordinary_again_with_its_person(client, session, unlocked_vault):
    who = _contact(client, "Sam Lee")
    kept = _raise(client, who, "The surprise party")
    _take_off(client, who, kept)
    for private in (True, False):
        _post(client, f"/contacts/{who}/privacy", {"private": private})
    note = _stored(session, kept["entry_id"])
    assert note.is_deleted and not note.is_private and "private with" not in note.content


def test_a_binned_points_note_is_sealed_on_a_move_into_a_private_space(client, session):
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": "correct horse"}).json()["token"]
    who = _contact(client, "Sam Lee")
    kept = _raise(client, who, "The surprise party")
    _take_off(client, who, kept)
    space = _post(client, "/spaces", {"name": "Shed", "is_private": True})["id"]
    _post(client, "/private-spaces/unlock", {"secret": "correct horse"})
    _post(client, f"/spaces/{space}/move", {"kind": "contact", "ids": [who]})
    with impersonate_workspace(session, ""):
        note = _stored(session, kept["entry_id"])
        assert note.is_private and note.is_deleted and note.workspace_id == space
        assert "surprise party" not in note.content


@pytest.mark.parametrize("texts", [["alpha", "beta"], ["beta"]])
def test_undo_after_a_join_puts_a_point_back_in_the_note_it_came_from(client, texts):
    keep, gone = _contact(client, "Kay"), _contact(client, "Gee")
    kept = [_raise(client, gone, text) for text in texts][-1]
    _raise(client, keep, "mine")
    joined = _post(client, f"/contacts/{keep}/join", {"other_id": gone})
    took = _take_off(client, keep, kept).json()
    back = _raise(client, keep, took["text"], line=took["line"], entry_id=took["entry_id"])
    assert back["entry_id"] == kept["entry_id"]
    _part(client, keep, joined)
    assert (_raised(client, keep), _raised(client, gone)) == (["mine"], texts)


@pytest.mark.parametrize("parted", [False, True])
def test_a_join_hands_on_a_points_note_hidden_by_hand(client, unlocked_vault, parted):
    keep, gone = _contact(client, "Kay"), _contact(client, "Gee")
    kept = _raise(client, gone, "The surprise party")
    _hide(client, kept["entry_id"])
    joined = _post(client, f"/contacts/{keep}/join", {"other_id": gone})
    if parted:
        _part(client, keep, joined)
    assert client.get(f"/entries/{kept['entry_id']}").json()["is_private"] is True
    _hide(client, kept["entry_id"], private=False)
    assert _raised(client, gone if parted else keep) == ["The surprise party"]


@pytest.mark.parametrize("parted", [False, True])
def test_a_join_hands_on_a_points_note_in_the_bin(client, parted):
    keep, gone = _contact(client, "Kay"), _contact(client, "Gee")
    kept = _raise(client, gone, "The spring dates")
    _take_off(client, gone, kept)
    joined = _post(client, f"/contacts/{keep}/join", {"other_id": gone})
    if parted:
        _part(client, keep, joined)
    _post(client, f"/bin/note/{kept['entry_id']}/restore", {})
    assert _raised(client, gone if parted else keep) == ["The spring dates"]


def test_a_note_unhidden_by_hand_forgets_that_it_went_private_with_its_person(client, unlocked_vault):
    who = _contact(client, "Sam Lee")
    kept = _raise(client, who, "The surprise party")
    _post(client, f"/contacts/{who}/privacy", {"private": True})
    _hide(client, kept["entry_id"], private=False)
    assert "private with" not in _content(client, kept["entry_id"])
    _hide(client, kept["entry_id"])
    _post(client, f"/contacts/{who}/privacy", {"private": False})
    assert client.get(f"/entries/{kept['entry_id']}").json()["is_private"] is True


def _points_of(book, contact):
    return [p.text for p in points_kept.points(points_kept.of(book.session, contact))]


def test_on_a_paired_computer_two_of_a_name_with_their_numbers_swapped_keep_their_own_points(pair):  # noqa: F811
    a, b, pull, _ = pair
    first, second = person(a), person(a, minute=2)
    a.write(points_kept.new(first, "The surprise party"), 3)
    assert _points_of(a, first) == ["The surprise party"]
    #: The other computer has them already, numbered the other way round.
    for row in (second, first):
        b.session.add(Contact(name=row.name, created_at=row.created_at, updated_at=row.updated_at))
        b.session.commit()
    pull(b)
    here = {row.created_at: row for row in every(b, Contact)}
    assert len(here) == 2 and here[first.created_at].id != first.id
    assert _points_of(b, here[second.created_at]) == []
    assert _points_of(b, here[first.created_at]) == ["The surprise party"]


def test_a_points_note_whose_person_is_not_here_is_shown_for_nobody(pair):  # noqa: F811
    a, b, _, _ = pair
    away, namesake = person(a), person(b, minute=9)
    b.write(points_kept.new(away, "The surprise party"), 3)
    assert (away.id, away.name) == (namesake.id, namesake.name)
    assert _points_of(b, namesake) == []


def test_contacts_added_in_one_moment_keep_their_own_points(client, session):
    one, two, alone = _contact(client, "Sam Lee"), _contact(client, "Sam Lee"), _contact(client, "Kay")
    for who in (one, two, alone):
        session.get(Contact, who).created_at = NOW
    session.commit()
    _raise(client, one, "The spring dates")
    assert [_raised(client, who) for who in (one, two, alone)] == [["The spring dates"], [], []]
    client.delete(f"/contacts/{one}")
    assert [_raised(client, who) for who in (two, alone)] == [[], []]
