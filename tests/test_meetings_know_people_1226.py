"""Meetings and people know each other: a contact's page lists their meetings by the day they were held, and a meeting
to come says how the last one ended, what is open with each person coming and whose birthday is near."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.core.database import Contact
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


def test_a_private_contact_is_told_nothing_about_meetings(client, session) -> None:
    priya = _contact(client, "Priya Shah")
    coming = _meeting(client, "Sync", "2026-12-28 14:00", ["Priya Shah"])
    _meeting(client, "Sync", "2026-12-10 14:00", ["Priya Shah"])
    assert len(_met(client, priya)) == 2
    session.get(Contact, priya).is_private = True
    session.commit()
    assert _met(client, priya) == []
    assert _before(client, coming)["people"] == []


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
    assert _before(client, gone) == {"last": None, "people": [], "birthdays": []}


def test_the_sheet_ticks_and_opens_with_what_to_know_before() -> None:
    """Source text: the sheet's boxes are the shared drawn check, the part before a meeting is its own request, so the sheet
    never waits for it, and both files are in the meetings bundle."""
    from tests._app_js import all_js_text

    js = all_js_text()
    bundle = js[js.index('meetings: ["/css/meetings-lazy.css"'):].split("]", 1)[0]
    assert "/js/list-kit.js" in bundle and bundle.index("/js/meetings.js") < bundle.index("/js/meetings-before.js")
    assert "const mark = kit.meetingTickBox(entryId, item, redraw);" in js
    assert "`/entries/${entryId}/meeting/before`" in js and "body.append(kit.meetingBefore(entryId, again));" in js
