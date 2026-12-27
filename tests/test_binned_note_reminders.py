"""A binned note's reminders go with it, are said by count, and come back with it (L-general-10051)."""

from datetime import timedelta

from tessellate.core.database import Reminder, utcnow


def _note(client, text="Dentist on Friday at 3pm"):
    return client.post("/entries", json={"content": text}).json()["id"]


def _reminder(client, entry_id, text="Call the dentist", **more):
    due = (utcnow() + timedelta(days=3)).replace(tzinfo=None).isoformat() + "+00:00"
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
    assert client.post("/duplicates/merge", json={"ids": [keep, fold], "use_ai": False}).status_code == 200
    assert _open(client) == [held]
    assert [r["entry_id"] for r in client.get("/reminders").json()] == [keep]
