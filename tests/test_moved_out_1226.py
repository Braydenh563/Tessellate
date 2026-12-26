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
    assert (since["way"], since["entry_id"], since["said"]) == ("since", new, NEW)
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
    assert client.post("/entries/moved/not-now", json={"key": key}).status_code == 200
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
    client.put(f"/reminders/{made['id']}", json={"due_at": row["moved"]["to"]})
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
    assert client.post(f"/entries/{new}/privacy", json={"private": True}).status_code == 200
    assert _moved(client, old) == [] == _moved(client, new)


def test_a_deleted_note_is_not_quoted(client):
    old, new = _write(client, OLD), _write(client, NEW)
    client.delete(f"/entries/{new}")
    assert _moved(client, old) == []
