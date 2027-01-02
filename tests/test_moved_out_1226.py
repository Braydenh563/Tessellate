"""A later note that moves a day says so on both notes, on the reminder set for it, and in Reminders' own list."""

from __future__ import annotations

import pytest

from tests._clock import SUITE_NOW, pin_clock

OLD = "Meeting with Priya, booking flow\n\nLaunch is 2 October"
NEW = "Priya rang, launch has to be 23 September now, the clinic opens a second room."


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _write(client, content: str) -> int:
    answer = client.post("/entries", json={"content": content})
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


def _moved(client, note_id: int) -> list[dict]:
    return client.get(f"/entries/{note_id}").json().get("moved", [])


def _days(client) -> list[tuple[int, str]]:
    return [(d["entry_id"], d["on"]) for d in client.get("/reminders/noted?limit=50").json()["dates"]]


def test_both_notes_quote_each_other(client):
    old, new = _write(client, OLD), _write(client, NEW)
    (since,), (changes,) = _moved(client, old), _moved(client, new)
    assert (since["way"], since["entry_id"], since["said"]) == ("since", new, "launch has to be 23 September now")
    assert (changes["way"], changes["entry_id"], changes["said"]) == ("changes", old, "Launch is 2 October")
    #: The one-line note is its own name; the meeting is named.
    assert (since["title"], changes["title"]) == ("", "Meeting with Priya, booking flow")
    rows = {row["id"]: row.get("moved") for row in client.get("/entries").json()}
    assert rows[old] == [since] and rows[new] == [changes]


def test_a_note_with_no_change_carries_nothing(client):
    note = _write(client, "Bought stamps")
    assert "moved" not in client.get(f"/entries/{note}").json()


def test_the_old_day_is_no_longer_offered(client):
    old, new = _write(client, OLD), _write(client, NEW)
    assert _days(client) == [(new, "2026-09-23")]
    key = _moved(client, old)[0]["key"]
    said = client.post("/entries/moved/not-now", json={"key": key})
    assert said.status_code == 200
    assert _moved(client, old) == [] == _moved(client, new)
    assert _days(client) == [(new, "2026-09-23"), (old, "2026-10-02")]
    client.post("/entries/moved/not-now", json={"key": key, "undo": True})
    assert len(_moved(client, old)) == 1


def test_a_move_told_from_and_to_is_offered_for_the_day_it_landed_on(client):
    _write(client, "The launch is 2 October")
    new = _write(client, "Pushed the launch from 2 October to 9 October")
    assert _days(client) == [(new, "2026-10-09")]


def test_the_reminder_is_offered_the_new_day_at_its_own_time(client):
    old = _write(client, OLD)
    made = client.post("/reminders", json={"text": "Launch", "due_at": "2026-10-02T09:00:00+00:00", "entry_id": old}).json()
    assert made["moved"] is None
    new = _write(client, NEW)
    (row,) = client.get("/reminders").json()
    assert (row["moved"]["entry_id"], row["moved"]["to"][:16], row["moved"]["off"]) == (new, "2026-09-23T09:00", False)
    (changes,) = _moved(client, new)
    assert (changes["reminder"]["id"], changes["reminder"]["to"]) == (made["id"], row["moved"]["to"])
    client.put(f"/reminders/{made['id']}", json={"due_at": row["moved"]["to"]})
    assert "reminder" not in _moved(client, new)[0]
    assert client.get("/reminders").json()[0]["moved"] is None


def test_a_thing_called_off_offers_no_day(client):
    note = _write(client, "Pottery class with Leo 14 October at 18:00")
    client.post("/reminders", json={"text": "Pottery", "due_at": "2026-10-14T18:00:00+00:00", "entry_id": note})
    _write(client, "Leo says pottery class is cancelled")
    (row,) = client.get("/reminders").json()
    assert (row["moved"]["off"], row["moved"]["to"]) == (True, None)
    assert _days(client) == []


def test_a_private_note_is_never_quoted(client, unlocked_vault):
    old, new = _write(client, OLD), _write(client, NEW)
    assert _moved(client, old)
    hidden = client.post(f"/entries/{new}/privacy", json={"private": True})
    assert hidden.status_code == 200
    assert _moved(client, old) == [] == _moved(client, new)


def test_a_deleted_note_is_not_quoted(client):
    old, new = _write(client, OLD), _write(client, NEW)
    client.delete(f"/entries/{new}")
    assert _moved(client, old) == []


def test_chat_lists_it_among_the_changes_of_mind(client):
    _write(client, OLD)
    _write(client, NEW)
    said = client.post("/chat", json={"question": "do my notes contradict each other"}).text
    assert "launch has to be 23 September now" in said and "Launch is 2 October" in said


def test_every_surface_that_opens_a_note_draws_the_line():
    from tests._app_js import JS_DIR as js

    for name, call in (("entry-card.js", "movedLines.card("), ("timeline-detail.js", "movedLines("), ("graph-popup-mentions.js", "movedLines.under(")):
        assert call in (js / name).read_text(encoding="utf-8"), name
    assert "movedLines.reminder(" in (js / "shell-reminders.js").read_text(encoding="utf-8")
    #: Saving the note that changes another reads the other again, so its line is there without a reload.
    assert "?.moved || []" in (js / "notes-list.js").read_text(encoding="utf-8")


OUT = "Booked the Lisbon trip: flying out Friday 9 October, back Monday 12 October."
MOVED_OUT = "The Lisbon trip has moved: we now fly out Saturday 10 October, back Tuesday 13 October."


def test_a_day_whose_reminder_was_carried_over_is_not_offered_again(client):
    old = _write(client, OLD)
    made = client.post("/reminders", json={"text": "Launch day checks", "due_at": "2026-10-02T09:00:00Z", "entry_id": old}).json()
    _write(client, NEW)
    assert [d["on"] for d in client.get("/reminders/noted").json()["dates"]] == ["2026-09-23"]
    client.put(f"/reminders/{made['id']}", json={"due_at": "2026-09-23T09:00:00Z"})
    assert client.get("/reminders/noted").json()["dates"] == []


@pytest.mark.parametrize(("notes", "question", "stands"), [
    ((OLD, NEW), "when is the launch?", "**Wednesday 23 September**"),
    ((OLD, NEW), "is the launch still on", "**Wednesday 23 September**"),
    (("Harlow site\n\nLaunch is 2 October", NEW), "when does Harlow launch", "**Wednesday 23 September**"),
    (("The boiler service is £90", "Boiler service has gone up to £110"), "how much is the boiler service", "**£110**"),
    (("Decided to use Webflow for the booking site", "We use Framer, not Webflow, for the booking site"), "what did I decide about the booking site", "**Framer**"),
    (("Pottery class is 2 October", "Pottery class is cancelled"), "when is pottery class", "It is off"),
    ((OUT, MOVED_OUT), "When do we fly to Lisbon?", "**Saturday 10 October**"),
    ((OUT, MOVED_OUT), "when are we back from Lisbon?", "**Tuesday 13 October**"),
    (("The fence is £4,200", "The fence is now £4,650, not £4,200"), "What is the latest on the fence price?", "**£4,650**"),
    (("Dentist with Dr. Patel 6 October at 9:30am", "The dentist rang: Dr. Patel is now on 8 October at 2pm"), "When is my dentist appointment?", "8 October"),
])
def test_chat_answers_with_what_stands_now(client, notes, question, stands):
    for note in notes:
        _write(client, note)
    said = client.post("/chat", json={"question": question}).json()["ai_response"]
    assert stands in said and "Before that" in said


def test_the_latest_on_a_thing_that_changed_twice_is_both(client):
    _write(client, "Dave quoted £4,200 for the back fence")
    _write(client, "Going with Hartley's Timber for the fence panels")
    _write(client, "Dave says the back fence is now £4,650, not £4,200")
    _write(client, "Not using Hartley's Timber after all, going with Oakfield Fencing for the fence panels")
    ask = lambda q: client.post("/chat", json={"question": q}).json()["ai_response"]  # noqa: E731
    both = ask("what's the latest on the fence?")
    assert "- **Oakfield Fencing**" in both and "- **£4,650**" in both
    priced = ask("what is the latest on the fence price?")
    assert "**£4,650**" in priced and "Oakfield" not in priced


def test_chat_says_a_reminder_is_still_on_the_old_day(client):
    old = _write(client, OLD)
    client.post("/reminders", json={"text": "Launch day checks", "due_at": "2026-10-02T09:00:00Z", "entry_id": old})
    _write(client, NEW)
    said = client.post("/chat", json={"question": "when is the launch"}).json()["ai_response"]
    assert "23 September" in said and "Launch day checks" in said and "still set for 2 October" in said


@pytest.mark.parametrize("question", ["when is the launch party", "when is the dentist", "when did I write about the launch", "how much is the launch"])
def test_chat_leaves_what_no_note_changed_to_the_other_readers(client, question):
    _write(client, OLD)
    _write(client, NEW)
    _write(client, "Launch party is 9 October at Nonna's")
    assert "Before that" not in client.post("/chat", json={"question": question}).json()["ai_response"]


DEBT = "I owe Priyanka $45 for the tickets. Pay her on Friday."


def _reminder(client, text: str, note: int | None = None) -> None:
    answer = client.post("/reminders", json={"text": text, "due_at": "2026-12-01T09:00:00Z", "entry_id": note})
    assert answer.status_code == 201, answer.text


def _offered(client) -> dict[str, dict]:
    return {row["text"]: row["moved"] for row in client.get("/reminders").json() if row["moved"]}


def test_a_debt_a_later_note_paid_offers_the_tick(client):
    """L-general-9653: Promises said square while "pay her" stayed open with nothing on its row."""
    note = _write(client, DEBT)
    _reminder(client, "pay her", note)
    _reminder(client, "Pay Priyanka back")
    #: Another person's, another thing on the same note, and nobody's name on no note: none of them was paid.
    _reminder(client, "Pay Dana back")
    _reminder(client, "call her", note)
    _reminder(client, "pay her")
    assert _offered(client) == {}
    paid = _write(client, "Paid Priyanka the $45 today.")
    offered = _offered(client)
    assert sorted(offered) == ["Pay Priyanka back", "pay her"]
    line = offered["pay her"]
    assert (line["done"], line["way"], line["entry_id"], line["said"]) == (True, "since", paid, "Paid Priyanka the $45 today.")
    got = client.post("/entries/moved/not-now", json={"key": line["key"]})
    assert got.status_code == 200
    assert _offered(client) == {}


def test_a_debt_still_owed_keeps_its_reminder_as_it_is(client):
    note = _write(client, DEBT)
    _write(client, "Paid Priyanka the $45 today.")
    _write(client, "I owe Priyanka $20 for the taxi.")
    _reminder(client, "Pay Priyanka back")
    assert "Pay Priyanka back" not in _offered(client)
    _reminder(client, "pay her for the tickets", note)
    assert "pay her for the tickets" in _offered(client)
