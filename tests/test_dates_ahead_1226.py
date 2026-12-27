"""The days your notes name that nobody is set to remind you of (free roam, 2026-12-26).

A birthday, a passport's last day and a promise's deadline were stored as dates and shown only on the Timeline, above
today, where nobody looks. The suite's clock is Saturday 1 August 2026, noon.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _write(client, content: str, **more) -> int:
    answer = client.post("/entries", json={"content": content, **more})
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


def _noted(client) -> list[dict]:
    return client.get("/reminders/noted?limit=50").json()["dates"]


def _said(client) -> list[tuple[str, str]]:
    return [(d["text"], d["on"]) for d in _noted(client)]


def _day(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(timezone.utc).date().isoformat()


def test_the_days_to_come_soonest_first_each_named_by_its_own_words(client):
    _write(client, "Passport expires 3 March 2027")
    _write(client, "Mum's birthday is 14 October")
    _write(client, "# Holiday\n\n- [ ] We fly to Lisbon on 9 September at 7:15am\n- [x] Pay the deposit by 7 September")
    _write(client, "On 20 August the plumber comes")
    assert _said(client) == [
        ("The plumber comes", "2026-08-20"),
        ("We fly to Lisbon", "2026-09-09"),
        ("Mum's birthday", "2026-10-14"),
        ("Passport expires", "2027-03-03"),
    ]


def test_each_brings_the_reminder_that_suits_it(client):
    _write(client, "Mum's birthday is 14 October")
    _write(client, "Passport expires 3 March 2027")
    _write(client, "Dentist on 9 September at 10am")
    _write(client, "Library card expires 12 August")
    by_text = {d["text"]: d["remind"] for d in _noted(client)}
    assert by_text["Mum's birthday"]["recurring"] == "FREQ=YEARLY"
    #: What runs out rings a month before, or as long as is left, and says the day itself.
    assert _day(by_text["Passport expires"]["due_at"]) == "2027-02-01"
    assert by_text["Passport expires"]["text"] == "Passport expires 3 March 2027"
    assert _day(by_text["Library card expires"]["due_at"]) == "2026-08-05"
    assert by_text["Dentist"]["alert_minutes"] == 60
    for remind in by_text.values():
        made = client.post("/reminders", json=remind)
        assert made.status_code == 201


def test_a_day_with_its_reminder_is_no_longer_offered(client):
    _write(client, "Passport expires 3 March 2027")
    _write(client, "Dentist on 9 September at 10am. Hygienist on 11 November.")
    for date in _noted(client)[:1] + _noted(client)[2:]:
        client.post("/reminders", json=date["remind"])
    assert _said(client) == [("Hygienist", "2026-11-11")]


def test_a_reminder_for_one_day_of_a_note_leaves_its_other_days_listed(client):
    note = _write(client, "House jobs\n- [ ] Ring the plumber on 8 August\n- [ ] Buy bulbs by 12 August")
    plumber = _noted(client)[0]["remind"]
    made = client.post("/reminders", json=plumber).json()
    assert _said(client) == [("Buy bulbs", "2026-08-12")]
    #: Ticked off, its line with it: the other is still to do.
    client.put(f"/reminders/{made['id']}", json={"done": True})
    assert "[x] Ring" in client.get(f"/entries/{note}").json()["content"]
    assert _said(client) == [("Buy bulbs", "2026-08-12")]
    #: One set ahead of a day the note does not name is still that day's.
    client.post("/reminders", json={"text": "Bulbs", "due_at": "2026-08-10T09:00:00Z", "entry_id": note})
    assert _said(client) == []


def test_not_this_one_and_its_undo(client):
    _write(client, "Mum's birthday is 14 October")
    key = _noted(client)[0]["key"]
    put_away = client.post("/reminders/noted/not-now", json={"key": key})
    assert put_away.json() == {"kept_back": True}
    assert _noted(client) == []
    client.post("/reminders/noted/not-now", json={"key": key, "undo": True})
    assert len(_noted(client)) == 1
    refused = client.post("/reminders/noted/not-now", json={"key": "date:1:whenever"})
    assert refused.status_code == 422


def test_what_is_not_a_plan_of_yours_is_left_out(client, session):
    from tessellate.core.database import Entry

    kept = {
        "is_private": True,
        "is_draft": True,
        "is_deleted": True,
        "archived_at": SUITE_NOW.replace(tzinfo=None),
        "source_url": "https://example.com/news",
    }
    for field, value in kept.items():
        note = _write(client, f"The hall is booked on 9 September ({field})")
        setattr(session.get(Entry, note), field, value)
        session.commit()
    _write(client, "Something next week, or next year. We met on 3 June.")
    assert _noted(client) == []


def test_a_promise_kept_since_is_not_brought_back(client):
    _write(client, "I told Priya I would send her the sensor quote by 20 August.")
    assert len(_noted(client)) == 1
    _write(client, "Sent Priya the sensor quote.")
    assert _noted(client) == []


def test_a_meeting_note_is_named_by_its_title(client):
    _write(client, "---\ntype: meeting\ndate: 2026-09-15\n---\n# Kickoff with Bristol\n\nAgenda to follow")
    assert _said(client) == [("Kickoff with Bristol", "2026-09-15")]


def test_the_page_is_cut_and_says_how_many_there_are(client):
    for day in range(10, 18):
        _write(client, f"Rehearsal number {day} on {day} September")
    answer = client.get("/reminders/noted").json()
    assert (len(answer["dates"]), answer["total"]) == (5, 8)


def test_the_same_thing_said_twice_or_already_set_is_listed_once(client):
    """"I need to send it by ..." and "Send it by ..." are one thing, and a reminder made by hand is that thing set."""
    _write(client, "I need to send Priya the sensor quote by 20 August")
    _write(client, "Send Priya the sensor quote by 20 August")
    assert _said(client) == [("Send Priya the sensor quote", "2026-08-20")]
    client.post("/reminders", json={"text": "send priya the sensor quote", "due_at": "2026-08-20T09:00:00Z"})
    assert _noted(client) == []


def test_a_day_a_clause_is_only_about_is_no_plan(client):
    _write(client, "A five-line journal\n\nOne line each: what I learned, what I am grateful for, what tomorrow needs.")
    _write(client, "Call the vet tomorrow")
    assert [text for text, _ in _said(client)] == ["Call the vet"]


def test_a_birthday_a_contact_already_holds_is_not_listed_from_the_note_too(client):
    added = client.post("/contacts", json={"name": "Priya", "birthday": "1990-10-14"})
    assert added.status_code in (200, 201)
    _write(client, "Priya's birthday is 14 October")
    _write(client, "Mum's birthday is 14 October")
    assert _said(client) == [("Mum's birthday", "2026-10-14")]


def test_a_birthday_party_is_that_day_alone_at_the_hour_it_says(client):
    _write(client, "Priya's birthday party is Saturday 5 September at The Crown, 7pm. Bring a bottle.")
    remind = _noted(client)[0]["remind"]
    assert remind["recurring"] == "none"
    assert datetime.fromisoformat(remind["due_at"]).astimezone(timezone.utc).hour == 19


@pytest.mark.parametrize(("line", "named"), [
    ("Remind me on 4 September to ring the dentist and confirm.", "Ring the dentist and confirm"),
    ("Remind me tomorrow to pay the deposit to Dave.", "Pay the deposit to Dave"),
    ("Please remind me on 4 September about the bins", "The bins"),
])
def test_an_asking_is_named_by_what_it_asks_for(client, line, named):
    _write(client, line)
    assert [d["text"] for d in _noted(client)] == [named]


def test_a_look_again_reads_only_what_changed(client, monkeypatch):
    """1.9 s a look at 5,000 notes: every day's words were put right again each time (L-general-6366)."""
    from tessellate.ai import dates_ahead, own_words, reminder_parser

    first = _write(client, "Send the recieved parcel back on 4 February 2027")
    _write(client, "Passport expires 3 March 2027")
    before = _noted(client)
    read: list[str] = []
    worded = reminder_parser.worded
    monkeypatch.setattr(dates_ahead.reminder_parser, "worded", lambda said: read.append(said) or worded(said))
    assert _noted(client) == before and read == []
    client.put(f"/entries/{first}", json={"content": "Post the parcel on 4 February 2027"})
    assert [date["text"] for date in _noted(client)] == ["Post the parcel", "Passport expires"]
    assert read == ["Post the parcel"]
    own_words.remember({"parcel", "zorblatt"})
    _noted(client)
    assert len(read) == 3, "a word that is now the person's own is never respelled, so all are read again"
