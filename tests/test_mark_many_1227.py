"""Archive and Favourites over many ticked notes are one change, not a request a note."""

from __future__ import annotations

import pytest


@pytest.mark.parametrize("mark, listed", [("archived", "/entries?archived=true"), ("favourite", "/entries")])
def test_many_notes_are_marked_and_unmarked_in_one_request(client, mark, listed):
    ids = [client.post("/entries", json={"content": f"Shed roof, part {n}"}).json()["id"] for n in range(4)]
    client.delete(f"/entries/{ids[3]}")

    def marked() -> list[int]:
        return sorted(row["id"] for row in client.get(listed).json() if mark == "archived" or row["pinned"])

    first = client.post("/entries/mark-many", json={"ids": [ids[0]], "mark": mark}).json()
    rest = client.post("/entries/mark-many", json={"ids": [*ids, 99999], "mark": mark}).json()
    assert first["changed"] == ids[:1] and rest["changed"] == ids[1:3], "one already so, in the bin or gone is passed over"
    assert marked() == ids[:3]
    back = client.post("/entries/mark-many", json={"ids": rest["changed"], "mark": mark, "on": False}).json()
    assert back["changed"] == ids[1:3] and marked() == ids[:1], "the Undo takes back its own"


def test_one_that_fails_leaves_none_of_them_changed(client, session, monkeypatch):
    from tessellate.core.database import Entry
    from tessellate.entry import manager

    ids = [client.post("/entries", json={"content": f"Shed roof, part {n}"}).json()["id"] for n in range(3)]
    real = manager.archive_entry

    def fails(at, entry, commit=True):
        if entry.id == ids[2]:
            raise RuntimeError("the disk is full")
        real(at, entry, commit)

    monkeypatch.setattr(manager, "archive_entry", fails)
    with pytest.raises(RuntimeError):
        manager.mark_many(session, ids, "archived", True)
    session.rollback()
    assert session.query(Entry).filter(Entry.archived_at.is_not(None)).count() == 0
