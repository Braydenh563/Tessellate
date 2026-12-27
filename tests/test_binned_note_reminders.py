"""A binned note's reminders go with it, are said by count, and come back with it (L-general-10051)."""

from datetime import timedelta
from itertools import count

import pytest

from tessellate.core import database
from tessellate.core.database import Reminder
from tessellate.entry import tidy
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture(autouse=True)
def _pinned(monkeypatch):
    #: Moving, not still: two things binned apart in time are told apart by when.
    seconds = count()
    pin_clock(monkeypatch, lambda: SUITE_NOW + timedelta(seconds=next(seconds)))


def _note(client, text="Dentist on Friday at 3pm"):
    return client.post("/entries", json={"content": text}).json()["id"]


def _reminder(client, entry_id, text="Call the dentist", **more):
    due = (database.utcnow() + timedelta(days=3)).replace(tzinfo=None).isoformat() + "+00:00"
    return client.post("/reminders", json={"text": text, "due_at": due, "entry_id": entry_id, **more}).json()["id"]


def _open(client):
    return [r["id"] for r in client.get("/reminders").json() if not r.get("done")]


def test_the_open_reminders_go_with_the_note_and_come_back(client):
    note = _note(client)
    one, two = _reminder(client, note), _reminder(client, note, "Pay the dentist")
    other = _reminder(client, None, "Water the plants")
    gone = client.delete(f"/entries/{note}")
    assert gone.headers["X-Reminders-Binned"] == "2"
    assert _open(client) == [other]
    back = client.post(f"/entries/{note}/restore")
    assert back.headers["X-Reminders-Restored"] == "2"
    assert sorted(_open(client)) == sorted([one, two, other])


def test_one_binned_by_hand_stays_in_the_bin_and_a_done_one_stays_done(client, session):
    note = _note(client)
    by_hand, done = _reminder(client, note, "Binned by hand"), _reminder(client, note, "Already done")
    client.delete(f"/reminders/{by_hand}")
    client.post(f"/reminders/{done}/complete")
    gone = client.delete(f"/entries/{note}")
    assert "X-Reminders-Binned" not in gone.headers
    client.post(f"/entries/{note}/restore")
    assert _open(client) == []
    assert session.get(Reminder, done).done and session.get(Reminder, done).deleted_at is None


def test_a_merge_moves_them_to_the_note_that_is_kept(client):
    keep, fold = _note(client, "Dentist"), _note(client, "Dentist again")
    held = _reminder(client, fold)
    merged = client.post("/duplicates/merge", json={"ids": [keep, fold], "use_ai": False})
    assert merged.status_code == 200
    assert _open(client) == [held]
    answer = client.get("/reminders")
    assert [r["entry_id"] for r in answer.json()] == [keep]


@pytest.mark.parametrize("path", ["/entries/{}/purge", "/recycle-bin/empty"])
def test_deleting_the_note_for_good_brings_its_reminder_back(client, path):
    """It stayed binned with no note, and the bin's expiry then destroyed it with nothing said."""
    note = _note(client)
    one = _reminder(client, note)
    client.delete(f"/entries/{note}")
    url = path.format(note)
    gone = client.delete(url) if "purge" in url else client.post(url)
    assert gone.status_code == 200
    [row] = [r for r in client.get("/reminders").json() if r["id"] == one]
    assert row["entry_id"] is None


def test_a_merge_undone_moves_them_back(client):
    keep, fold = _note(client, "Dentist on Monday"), _note(client, "Dentist on Monday.")
    one = _reminder(client, fold)
    merged = client.post("/duplicates/merge", json={"ids": [keep, fold], "use_ai": False}).json()
    client.post(f"/entries/{fold}/restore")
    back = client.post("/duplicates/reminders", json={"moves": merged["moved_reminders"]})
    assert back.status_code == 200
    answer = client.get("/reminders")
    assert [r["entry_id"] for r in answer.json() if r["id"] == one] == [fold]


def test_tidys_merge_undone_moves_them_back(client, session):
    keep, fold = _note(client, "Dentist on Monday"), _note(client, "Dentist on Monday.")
    one = _reminder(client, fold)
    done = tidy.merge_pair(session, keep, fold)
    tidy.undo(session, done["undo_id"])
    session.commit()
    answer = client.get("/reminders")
    assert [r["entry_id"] for r in answer.json() if r["id"] == one] == [fold]


def test_deleting_the_note_for_good_says_its_reminders_stay(client):
    for path, method in (("/entries/{}/purge", "delete"), ("/recycle-bin/empty", "post")):
        note = client.post("/entries", json={"content": "Water the plants"}).json()["id"]
        client.post("/reminders", json={"text": "Water", "due_at": "2031-01-01T09:00:00+00:00", "entry_id": note})
        client.delete(f"/entries/{note}")
        gone = getattr(client, method)(path.format(note))
        assert gone.headers["X-Reminders-Kept"] == "1", path


def test_undoing_a_merge_onto_a_note_that_is_gone_is_a_404(client):
    missing = client.post("/duplicates/reminders", json={"moves": {"99999": [1]}})
    assert missing.status_code == 404
