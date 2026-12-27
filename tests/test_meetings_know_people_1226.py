"""Meetings and people know each other: a contact's page lists their meetings by the day they were held, and a meeting
to come says how the last one ended, what is open with each person coming and whose birthday is near."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core import vault
from tests._clock import pin_clock

NOW = datetime(2026, 12, 24, 10, 30)


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, NOW)


def _contact(client, name: str, **more) -> int:
    made = client.post("/contacts", json={"name": name, **more})
    assert made.status_code == 201, made.text
    return made.json()["id"]


def _meeting(client, title: str, when: str, who: list[str], decisions=(), actions=()) -> int:
    made = client.post("/meetings", json={"title": title, "when": when, "attendees": who}).json()["id"]
    if decisions:
        client.post(f"/entries/{made}/meeting/append", json={"section": "Decisions", "lines": [f"- {d}" for d in decisions]})
    if actions:
        client.post(f"/entries/{made}/meeting/append", json={"section": "Action items", "lines": [f"- {a}" for a in actions]})
    return made


def _met(client, contact: int) -> list[tuple[str, str, bool]]:
    return [(m["title"], m["at"], m["coming"]) for m in client.get(f"/contacts/{contact}").json()["meetings"]]


def _before(client, meeting: int) -> dict:
    answer = client.get(f"/entries/{meeting}/meeting/before")
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_a_contacts_meetings_are_listed_by_the_day_they_were_held(client) -> None:
    priya = _contact(client, "Priya Shah")
    _meeting(client, "Harbour sync", "2026-12-28 14:00", ["Priya Shah"])
    _meeting(client, "Harbour sync", "2026-12-10 14:00", ["Priya Shah", "Tomas"])
    _meeting(client, "One to one", "2026-12-17 09:00", ["Priya"])
    _meeting(client, "Without her", "2026-12-18 09:00", ["Tomas"])
    assert _met(client, priya) == [
        ("Harbour sync", "2026-12-28 14:00", True),
        ("One to one", "2026-12-17 09:00", False),
        ("Harbour sync", "2026-12-10 14:00", False),
    ]


def test_a_first_name_two_contacts_share_is_neither_of_them(client) -> None:
    first, second = _contact(client, "Sam Okafor"), _contact(client, "Sam Lee")
    _meeting(client, "Sync", "2026-12-10 14:00", ["Sam"])
    assert _met(client, first) == _met(client, second) == []


def test_a_day_with_no_time_is_still_to_come_all_that_day(client) -> None:
    priya = _contact(client, "Priya Shah")
    _meeting(client, "Away day", "2026-12-24", ["Priya"])
    _meeting(client, "Stand-up", "2026-12-24 09:00", ["Priya"])
    assert _met(client, priya) == [("Away day", "2026-12-24", True), ("Stand-up", "2026-12-24 09:00", False)]


def test_a_private_contact_is_told_nothing_about_meetings(client, unlocked_vault) -> None:
    priya = _contact(client, "Priya Shah")
    coming = _meeting(client, "Sync", "2026-12-28 14:00", ["Priya Shah"])
    _meeting(client, "Sync", "2026-12-10 14:00", ["Priya Shah"])
    assert len(_met(client, priya)) == 2
    made = client.post(f"/contacts/{priya}/privacy", json={"private": True})
    assert made.status_code == 200, made.text
    assert _met(client, priya) == []
    assert _before(client, coming)["people"] == []


def test_a_locked_private_contact_reads_like_anyone_with_no_contact(client, unlocked_vault) -> None:
    """Silence about one name would say whose contact is private, so while it is locked both are answered alike."""
    priya = _contact(client, "Priya Shah")
    sheets = {}
    for name in ("Priya Shah", "Tomas Reyes"):
        sheets[name] = _meeting(client, f"With {name}", "2026-12-28 14:00", [name])
        _meeting(client, f"With {name}", "2026-12-10 14:00", [name])
    hidden = client.post(f"/contacts/{priya}/privacy", json={"private": True})
    assert hidden.status_code == 200
    vault.close()

    def said(name: str) -> list[dict]:
        rows = _before(client, sheets[name])["people"]
        return [{**row, "name": "", "last_met": {**(row["last_met"] or {}), "id": 0, "title": ""}} for row in rows]

    assert said("Priya Shah") == said("Tomas Reyes")
    assert all(row["contact"] is None for row in said("Priya Shah"))


def test_the_next_one_says_how_the_last_one_ended(client) -> None:
    _meeting(client, "Harbour sync", "2026-11-10 14:00", ["Priya"], ["An older decision"])
    last = _meeting(client, "Harbour sync", "2026-12-10 14:00", ["Priya", "Tomas"], ["Ship on Friday"], ["[ ] Book the ferry @Tomas", "[x] Send the plan"])
    _meeting(client, "Garden club", "2026-12-20 14:00", ["Priya"], ["Prune the roses"])
    coming = _meeting(client, "Harbour sync", "2026-12-28 14:00", ["Priya"])
    said = _before(client, coming)["last"]
    assert (said["id"], said["at"], said["decisions"]) == (last, "2026-12-10 14:00", ["Ship on Friday"])
    assert [item["text"] for item in said["open"]] == ["Book the ferry @Tomas"]


def test_another_name_with_the_same_people_follows_on_too(client) -> None:
    _contact(client, "Priya Shah")
    last = _meeting(client, "Meeting", "2026-12-10 14:00", ["Priya Shah"], ["Paint it blue"])
    coming = _meeting(client, "Catch up", "2026-12-28 14:00", ["Priya"])
    assert _before(client, coming)["last"]["id"] == last
    other = _meeting(client, "Boat show", "2026-12-28 16:00", ["Priya", "Tomas"])
    assert _before(client, other)["last"] is None


def test_what_is_open_with_each_person_coming_and_a_birthday_near(client) -> None:
    priya = _contact(client, "Priya Shah", birthday="1990-12-30")
    client.post("/entries", json={"content": "Called Priya Shah. I'll send Priya Shah the tide tables by Friday."})
    coming = _meeting(client, "Harbour sync", "2026-12-28 14:00", ["Priya", "Nobody Known"])
    said = _before(client, coming)
    (row,) = said["people"]
    assert (row["name"], row["contact"]) == ("Priya Shah", priya)
    assert "tide tables" in row["promises"][0]["what"]
    assert [(b["name"], b["day"]) for b in said["birthdays"]] == [("Priya Shah", "2026-12-30")]


def test_a_meeting_gone_by_says_nothing(client) -> None:
    _meeting(client, "Harbour sync", "2026-12-01 14:00", ["Priya"], ["Ship on Friday"])
    gone = _meeting(client, "Harbour sync", "2026-12-20 14:00", ["Priya"])
    assert _before(client, gone) == {"remind": None, "last": None, "people": [], "birthdays": []}


def _own_reminder(client, meeting: int) -> tuple | None:
    remind = _before(client, meeting)["remind"]
    rows = {r["id"]: r for r in client.get("/reminders?include_done=false").json()}
    row = rows.get(remind["id"]) if remind else None
    return row and (row["text"], row["due_at"][:16], row["alert_minutes"])


def test_a_meeting_is_reminded_of_once_and_the_reminder_moves_with_it(client) -> None:
    meeting = _meeting(client, "Harbour sync", "2026-12-28 14:00", ["Priya"])
    assert _before(client, meeting)["remind"] == {"id": None, "minutes": 10}
    first, again = (client.post(f"/entries/{meeting}/meeting/remind-start") for _ in range(2))
    assert first.status_code == 201 and first.json()["id"] == again.json()["id"]
    assert _own_reminder(client, meeting) == ("Harbour sync", "2026-12-28T14:00", 10)
    text = client.get(f"/entries/{meeting}").json()["content"]
    moved = text.replace("2026-12-28 14:00", "2026-12-29 09:30").replace("# Harbour sync", "# Harbour and boats")
    saved = client.put(f"/entries/{meeting}", json={"content": moved}).json()
    assert saved["reminders_moved"] == 1
    assert _own_reminder(client, meeting) == ("Harbour and boats", "2026-12-29T09:30", 10)


@pytest.mark.parametrize("when", ["2026-12-28", "2026-12-24 09:00", ""])
def test_a_meeting_with_no_time_to_come_has_no_reminder_to_offer(client, when) -> None:
    meeting = _meeting(client, "Harbour sync", when, ["Priya"])
    assert _before(client, meeting)["remind"] is None
    refused = client.post(f"/entries/{meeting}/meeting/remind-start")
    assert refused.status_code == 422


def test_a_meetings_reminder_brings_what_is_open_with_everybody_coming(client) -> None:
    client.post("/entries", json={"content": "Tomas Reyes said he will lend me the projector."})
    meeting = _meeting(client, "Harbour sync", "2026-12-28 14:00", ["Priya Shah", "Tomas Reyes"])
    reminder = client.post(f"/entries/{meeting}/meeting/remind-start").json()["id"]
    brief = client.get(f"/reminders/{reminder}/brief/promises").json()
    assert [p["what"] for p in brief["promises"]] == ["Lend me the projector"]


def test_the_sheet_ticks_and_opens_with_what_to_know_before() -> None:
    """Source text: the sheet's boxes are the shared drawn check, the part before a meeting is its own request, so the sheet
    never waits for it, and both files are in the meetings bundle."""
    from tests._app_js import all_js_text

    js = all_js_text()
    bundle = js[js.index('meetings: ["/css/meetings-lazy.css"'):].split("]", 1)[0]
    assert "/js/list-kit.js" in bundle and bundle.index("/js/meetings.js") < bundle.index("/js/meetings-before.js")
    assert "const mark = kit.meetingTickBox(entryId, item, redraw);" in js
    assert "`/entries/${entryId}/meeting/before`" in js and "body.append(kit.meetingBefore(entryId, again));" in js


def _rows(client) -> list:
    return client.get("/reminders").json()


def test_a_snoozed_meeting_reminder_is_still_its_own_and_follows_it(client) -> None:
    meeting = _meeting(client, "Harbour sync", "2026-12-28 14:00", ["Priya"])
    made = client.post(f"/entries/{meeting}/meeting/remind-start").json()
    #: The snooze, then an edit of the row that names the kind the list said.
    client.put(f"/reminders/{made['id']}", json={"due_at": "2026-12-28T14:30:00Z", "snoozed": True})
    client.put(f"/reminders/{made['id']}", json={"kind": made["kind"], "priority": "high"})
    assert _before(client, meeting)["remind"]["id"] == made["id"]
    answer = client.post(f"/entries/{meeting}/meeting/remind-start")
    assert answer.json()["id"] == made["id"]
    assert [(r["id"], r["kind"]) for r in _rows(client)] == [(made["id"], "reminder")]
    text = client.get(f"/entries/{meeting}").json()["content"]
    client.put(f"/entries/{meeting}", json={"content": text.replace("# Harbour sync", "# Harbour and boats")})
    assert _own_reminder(client, meeting) == ("Harbour and boats", "2026-12-28T14:30", 10)
    text = client.get(f"/entries/{meeting}").json()["content"]
    client.put(f"/entries/{meeting}", json={"content": text.replace("2026-12-28 14:00", "2026-12-29 09:30")})
    assert _own_reminder(client, meeting) == ("Harbour and boats", "2026-12-29T09:30", 10)


def test_a_binned_meetings_reminder_rests_with_it_and_comes_back(client) -> None:
    meeting = _meeting(client, "Harbour sync", "2026-12-28 14:00", ["Priya"])
    made = client.post(f"/entries/{meeting}/meeting/remind-start").json()["id"]
    by_hand = client.post("/reminders", json={"text": "Bring the maps", "due_at": "2026-12-28T12:00:00Z", "entry_id": meeting}).json()["id"]
    client.delete(f"/entries/{meeting}")
    #: A reminder somebody set on the note goes with it too (L-general-10051: nothing is left open naming no note).
    assert _rows(client) == []
    client.post(f"/entries/{meeting}/restore")
    assert sorted(r["id"] for r in _rows(client)) == [made, by_hand]


def test_a_meeting_reminder_binned_by_hand_stays_binned_when_the_note_comes_back(client, monkeypatch) -> None:
    meeting = _meeting(client, "Harbour sync", "2026-12-28 14:00", ["Priya"])
    made = client.post(f"/entries/{meeting}/meeting/remind-start").json()["id"]
    client.delete(f"/reminders/{made}")
    #: The note goes later: the two are told apart by when each went.
    pin_clock(monkeypatch, NOW.replace(minute=45))
    client.delete(f"/entries/{meeting}")
    client.post(f"/entries/{meeting}/restore")
    assert _rows(client) == []
