"""Restore all in the Bin, its Undo, and privacy over many notes: each is all of it or none of it. A failure part way left some
things moved and the rest not, and offered no Undo for the ones that were (the data-safety review of 2026-12-27)."""

from __future__ import annotations

import pytest

from tessellate.api import routes_files
from tessellate.core import deps, undo_bin, vault
from tessellate.core.database import Entry, Goal, MediaUpload
from tessellate.core.one_change import whole
from tessellate.entry import manager, manager_private
from tests.test_bin_restore_all_10606 import _held, _note, _ok, full  # noqa: F401  (a fixture)


def _data() -> dict:
    root = deps.get_config().data_dir
    return {"media": {p.name for p in (root / "media").glob("*") if p.is_file()}, "stashes": {s.token for s in undo_bin.stashes(root)}}


def _fails(client, path: str, body: dict | None = None) -> None:
    """The act stops on a full disk: a 500 or the error itself, as the test client passes it on."""
    try:
        refused = client.post(path, json=body)
        assert refused.status_code >= 500
    except OSError:
        pass


def test_a_restore_all_that_fails_at_a_file_leaves_everything_in_the_bin(client, session, full, monkeypatch):  # noqa: F811
    before, files = _held(client), _data()

    def broken(*_args, **_kwargs):
        raise OSError("no space left")

    monkeypatch.setattr(routes_files.uploads_repo, "restore_attachment", broken)
    _fails(client, "/bin/restore-all")
    assert (_held(client), _data()) == (before, files)
    session.expire_all()
    assert session.get(Entry, full["note"]).is_deleted
    monkeypatch.undo()
    answer = _ok(client.post("/bin/restore-all"))
    assert (answer["count"], answer["left"]) == (8, 0) and _data()["stashes"] == set()


def test_an_undo_of_it_that_fails_leaves_everything_out_of_the_bin(client, session, full, monkeypatch):  # noqa: F811
    moved, files = _ok(client.post("/bin/restore-all"))["moved"], _data()

    def broken(*_args, **_kwargs):
        raise OSError("no space left")

    monkeypatch.setattr(routes_files.manager_purge, "delete_attachment", broken)
    _fails(client, "/bin/fill", moved)
    assert _held(client) == 0 and _data() == files, "and no second copy of a file waits in the bin"
    monkeypatch.undo()
    assert _ok(client.post("/bin/fill", json=moved))["count"] == 8


def test_more_notes_than_one_change_holds_still_answers_what_moved(client, session, monkeypatch):
    ids = [_note(client, f"Quince {n}") for n in range(5)]
    _ok(client.post("/entries/bin-many", json={"ids": ids}))
    monkeypatch.setattr(manager, "MOVE_AT_ONCE", 2)
    real, seen = manager.restore_entry, []

    def third_fails(session, entry, alone=True):
        seen.append(entry.id)
        if len(seen) == 3:
            raise OSError("no space left")
        real(session, entry, alone=alone)

    monkeypatch.setattr(manager, "restore_entry", third_fails)
    answer = _ok(client.post("/bin/restore-all"))
    assert (answer["count"], answer["left"]) == (2, 3) and len(answer["moved"]["rows"]["note"]) == 2
    monkeypatch.setattr(manager, "restore_entry", real)
    assert _ok(client.post("/bin/fill", json=answer["moved"]))["left"] == 5


def test_one_change_puts_the_commit_back_whatever_happens(session):
    for fails in (False, True):
        try:
            with whole(session):
                session.add(Goal(title=f"Goal {fails}"))
                session.commit()
                assert session.in_transaction()
                if fails:
                    raise ValueError
        except ValueError:
            pass
        assert "commit" not in vars(session)
    assert [goal.title for goal in session.query(Goal)] == ["Goal False"]


@pytest.mark.parametrize("private", [True, False])
@pytest.mark.parametrize("relocked", [True, False])
def test_a_vault_that_locks_part_way_changes_no_note(client, session, open_vault, monkeypatch, private, relocked):
    ids = [_note(client, f"Bank words {n}") for n in range(4)]
    if not private:
        _ok(client.post("/entries/privacy-many", json={"ids": ids, "private": True}))
    before = {row.id: (row.content, row.is_private) for row in session.query(Entry).filter(Entry.id.in_(ids))}
    real, seen, key = manager_private.reminders_follow, [], vault.key()

    def locks(*args):  # inside the second note, not between two
        seen.append(1)
        if len(seen) == 2:
            vault.close()
            if relocked:
                vault.set_key(bytes(bytearray(key)))
        return real(*args)

    monkeypatch.setattr(manager_private, "reminders_follow", locks)
    answer = client.post("/entries/privacy-many", json={"ids": ids, "private": private})
    assert answer.status_code == 409, answer.text
    session.expire_all()
    assert {row.id: (row.content, row.is_private) for row in session.query(Entry).filter(Entry.id.in_(ids))} == before


def test_one_note_is_not_left_half_sealed_either(client, session, open_vault, monkeypatch):
    note = _note(client, "Bank words")
    monkeypatch.setattr(manager_private, "reminders_follow", lambda *_args: vault.close())
    refused = client.post(f"/entries/{note}/privacy", json={"private": True})
    assert refused.status_code == 409
    session.expire_all()
    assert session.get(Entry, note).content == "Bank words" and not session.get(Entry, note).is_private


def test_a_file_restored_on_its_own_still_leaves_the_bin_with_its_row(client, session, monkeypatch):
    from tests.test_bin_restore_all_10606 import PNG

    made = _ok(client.post("/media/upload", files={"file": ("bed.png", PNG, "image/png")}))
    token = _ok(client.delete(f"/media/{made['id']}"))["undo_token"]
    assert undo_bin.holds(deps.get_config().data_dir, token)
    _ok(client.post("/media/restore", json={"token": token}))
    assert not undo_bin.holds(deps.get_config().data_dir, token) and session.query(MediaUpload).count() == 1
