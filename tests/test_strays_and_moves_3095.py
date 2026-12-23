"""Nothing somebody still needs is taken for left over, and a move into a private space is sealed at once.

Found by the review of this work: Check and repair deleted every attached file and recording of a locked private
space, of a space hidden from All spaces, and of a notebook kept beside this one; the rewrite of an older notebook
would have put an empty file in its place had the copy gone; and a space deleted into a private one left its category
and group names in the open until the next unlock."""

from __future__ import annotations

import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from tessellate.core import backup, backup_files, backup_tidy, deps, selfcheck, spacelock
from tests.test_private_space_files import _attach, _attachment_path, _h, _space, _unlock, signed_in  # noqa: F401  # a fixture


@pytest.fixture
def old_file(monkeypatch):
    """Files are judged against a clock two hours on, so none is young."""
    real = selfcheck._now
    monkeypatch.setattr(selfcheck, "_now", lambda: real() + __import__("datetime").timedelta(hours=2))


def _checked(client, **headers) -> list[str]:
    reply = client.post("/debug/health/self-check", headers=headers)
    assert reply.status_code == 200, reply.text
    return reply.json()["repaired"]


def _stray():
    path = deps.get_config().uploads_dir / "nobody.pdf"
    path.write_bytes(b"x")
    return path


def test_a_locked_private_spaces_file_is_not_a_stray(signed_in, old_file):  # noqa: F811
    space = _space(signed_in)
    _unlock(signed_in)
    kept, stray = _attachment_path(_attach(signed_in, space)[1]), _stray()
    spacelock.close_all()
    assert "Removed 1 attached file that no note named." in _checked(signed_in)
    assert kept.exists() and not stray.exists()


def test_a_file_in_a_space_hidden_from_all_spaces_is_not_a_stray(signed_in, old_file):  # noqa: F811
    space = signed_in.post("/spaces", json={"name": "Quiet"}).json()["id"]
    reply = signed_in.put(f"/spaces/{space}", json={"hidden_from_all": True})
    assert reply.status_code == 200
    kept, stray = _attachment_path(_attach(signed_in, space)[1]), _stray()
    _checked(signed_in, **{"X-Workspace-ID": "all"})
    assert kept.exists() and not stray.exists()


@pytest.mark.parametrize("name", ["memorymap.db", "memorymap.db.older-version-20261103-093000", "tessellate.db.damaged-20261103-093000"])
def test_a_file_a_notebook_kept_beside_this_one_names_is_not_a_stray(signed_in, old_file, name):  # noqa: F811
    named, stray = _stray(), deps.get_config().uploads_dir / "nobody2.pdf"
    stray.write_bytes(b"y")
    aside = deps.get_config().data_dir / name
    with sqlite3.connect(aside) as db:
        db.execute("CREATE TABLE attachments (stored_name TEXT)")
        db.execute("INSERT INTO attachments VALUES ('nobody.pdf')")
    db.close()
    _checked(signed_in)
    assert named.exists() and not stray.exists()


def test_nothing_goes_while_a_damaged_notebook_cannot_say_what_it_names(signed_in, old_file):  # noqa: F811
    stray = _stray()
    (deps.get_config().data_dir / "tessellate.db.damaged-20261103-093000").write_bytes(b"not a database at all" * 400)
    assert not [line for line in _checked(signed_in) if line.startswith("Removed")]
    assert stray.exists()


def _notebook(folder):
    path = folder / "tessellate.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE entries (id INTEGER PRIMARY KEY, content TEXT)")
        db.executemany("INSERT INTO entries (content) VALUES (?)", [(f"note {n}",) for n in range(50)])
    db.close()
    return path


def _notes(path) -> int:
    db = sqlite3.connect(path)
    try:
        return db.execute("SELECT count(*) FROM entries").fetchone()[0]
    finally:
        db.close()


@pytest.mark.parametrize("harm", ["gone", "emptied", "short"])
def test_a_copy_that_lost_its_rows_never_replaces_the_notebook(tmp_path, monkeypatch, harm):
    path, fresh = _notebook(tmp_path), tmp_path / "tessellate.db.partial"
    real = backup_tidy._open

    def opened(which):
        if which == fresh and harm == "gone":
            fresh.unlink()
        elif which == fresh and harm == "emptied":
            os.truncate(fresh, 0)
        elif which == fresh:
            with sqlite3.connect(fresh) as db:
                db.execute("DELETE FROM entries WHERE id > 40")
            db.close()
        return real(which)

    monkeypatch.setattr(backup_tidy, "_open", opened)
    monkeypatch.setattr("tessellate.search.index_store.repopulate", lambda connection: None)
    monkeypatch.setattr(backup_tidy.backup, "optimize_fts", lambda connection: None)
    with pytest.raises(sqlite3.Error):
        backup_tidy._swap_in_a_clean_copy(path, fresh)
    assert _notes(path) == 50


def _names() -> set[str]:
    db = sqlite3.connect(deps.get_config().db_path)
    try:
        return {name for table in ("categories", "note_groups") for (name,) in db.execute(f"SELECT name FROM {table}")}  # noqa: S608
    finally:
        db.close()


def _plain_space(client) -> tuple[str, int]:
    plain = client.post("/spaces", json={"name": "Plain"}).json()["id"]
    note = client.post("/entries", json={"content": "a note body", "category": "Oncology"}, headers=_h(plain))
    assert note.status_code == 201, note.text
    reply = client.post("/groups", json={"name": "Biopsy"}, headers=_h(plain))
    assert reply.status_code in (200, 201)
    return plain, note.json()["id"]


def test_a_space_deleted_into_a_private_one_is_sealed_at_once_and_undo_opens_it(signed_in):  # noqa: F811
    private = _space(signed_in)
    _unlock(signed_in)
    plain, note = _plain_space(signed_in)
    gone = signed_in.delete(f"/spaces/{plain}?move_to={private}")
    assert gone.status_code == 200, gone.text
    assert not {"Oncology", "Biopsy"} & _names()
    inside = signed_in.get(f"/entries/{note}", headers=_h(private)).json()
    assert inside["content"] == "a note body" and inside["is_private"]
    back = signed_in.post("/spaces/restore", json=gone.json()["restore"])
    assert back.status_code in (200, 201), back.text
    assert {"Oncology", "Biopsy"} <= _names()
    again = signed_in.get(f"/entries/{note}", headers=_h(plain)).json()
    assert again["content"] == "a note body" and not again["is_private"]


def test_a_locked_private_space_takes_and_gives_back_nothing(signed_in):  # noqa: F811
    private = _space(signed_in)
    _unlock(signed_in)
    plain, _note = _plain_space(signed_in)
    spacelock.close_all()
    reply = signed_in.delete(f"/spaces/{plain}?move_to={private}")
    assert reply.status_code == 423
    _unlock(signed_in)
    gone = signed_in.delete(f"/spaces/{plain}?move_to={private}")
    spacelock.close_all()
    reply = signed_in.post("/spaces/restore", json=gone.json()["restore"])
    assert reply.status_code == 423


@pytest.mark.parametrize("folder", ["a#b", "q?x", "50%25", "plain"])
def test_a_notebook_is_read_in_a_folder_of_any_name(tmp_path, folder):
    """`#` and `?` end the path in an SQLite address: an empty notebook was read, or made, beside it, and its files were strays."""
    path = tmp_path / folder / "memorymap.db"
    path.parent.mkdir()
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE attachments (stored_name TEXT)")
        db.execute("INSERT INTO attachments VALUES ('old.pdf')")
        db.commit()
    assert backup_files.named_by(path, whole=True) == {"uploads/old.pdf"}
    assert backup.check_at_boot(path)["ok"]
    backup.verify_copy(path)
    assert [one.name for one in tmp_path.iterdir()] == [folder]


def test_every_notebook_is_opened_through_the_one_door():
    raw = [path.name for path in (Path(backup.__file__).parents[1]).rglob("*.py") if re.search(r"mode=r[ow]\b", path.read_text(encoding="utf-8"))]
    assert raw == [], "backup_read.open_file"
