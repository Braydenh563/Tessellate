"""A fault in the search index is not a damaged notebook (`core/filecheck.py`, L-general-3307).

SQLite 3.44.0 to 3.46.0 says "malformed inverted index" after a note is saved
and filed (its own fault, fixed in 3.46.1): the start said the notebook was
damaged and a restore refused the copy.
"""

from __future__ import annotations

import sqlite3

import pytest

from tessellate.core import backup, deps, filecheck

NOISE = "malformed inverted index for FTS5 table main.entries_fts"


def _break_index(path) -> None:
    """The index says a word is in a note it is not in: a real fault, on any SQLite that checks for one."""
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO entries_fts(entries_fts, rowid, content, tags) VALUES('delete', 1, 'never there', '[]')")
        db.execute("INSERT INTO entries_fts(rowid, content, tags) VALUES(1, 'words no note has', '[]')")
    db.close()


needs_index_check = pytest.mark.skipif(sqlite3.sqlite_version_info < (3, 44), reason="this SQLite does not check an index")


def test_rows_are_split_into_damage_and_index():
    assert filecheck.split(["ok"]) == ([], [])
    assert filecheck.split([NOISE]) == ([], [NOISE])
    assert filecheck.split([NOISE, "Page 3 is never used"]) == (["Page 3 is never used"], [NOISE])


def test_saving_and_filing_notes_leaves_the_file_whole(client, app_state):
    for n in range(6):
        client.post("/entries", json={"content": f"a line the owner wrote {n}"})
    backup.forget_boot_check(app_state.db_path)
    assert client.get("/backups/integrity").json()["ok"] is True
    full = client.post("/debug/health/integrity").json()
    assert full["ok"] is True


@needs_index_check
def test_a_broken_index_is_mended_at_the_start_and_search_answers(client, app_state):
    client.post("/entries", json={"content": "marmalade on toast"})
    _break_index(app_state.db_path)
    backup.forget_boot_check(app_state.db_path)
    from tessellate.api import app as app_module

    app_module._check_notebook_file()
    with sqlite3.connect(app_state.db_path) as db:
        assert filecheck.check(db) == ([], [])
        assert db.execute("SELECT rowid FROM entries_fts WHERE entries_fts MATCH 'marmalade'").fetchall() == [(1,)]
    db.close()
    assert client.get("/backups/integrity").json()["ok"] is True


@needs_index_check
def test_a_copy_with_a_broken_index_is_restored_with_a_good_one(client, app_state):
    client.post("/entries", json={"content": "marmalade on toast"})
    deps.get_db().optimize()
    copy = backup.backups_dir(app_state.data_dir) / "tessellate-20260101-000000.db"
    copy.write_bytes(app_state.db_path.read_bytes())
    _break_index(copy)
    reply = client.post("/backups/restore", json={"name": copy.name})
    assert reply.status_code == 200, reply.text
    with sqlite3.connect(app_state.db_path) as db:
        assert filecheck.check(db, full=True) == ([], [])
    db.close()


def test_damage_to_the_notes_is_still_damage(tmp_path):
    path = tmp_path / "n.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE entries (id INTEGER PRIMARY KEY, content)")
        db.executemany("INSERT INTO entries (content) VALUES (?)", [("x" * 500,)] * 200)
    db.close()
    raw = bytearray(path.read_bytes())
    raw[4096 * 3 : 4096 * 5] = b"\xff" * 8192
    path.write_bytes(raw)
    assert backup.check_at_boot(path)["ok"] is False


def test_a_damaged_notebook_can_be_replaced_by_its_backup(client, app_state):
    """The notice says "open backups"; the safety copy of the damaged file must not stop the restore."""
    for n in range(40):
        client.post("/entries", json={"content": f"line {n} " + "word " * 60})
    name = client.post("/backups").json()["name"]
    deps.get_db().optimize()
    deps.get_db().engine.dispose()
    raw = bytearray(app_state.db_path.read_bytes())
    with sqlite3.connect(app_state.db_path) as db:
        root = db.execute("SELECT rootpage FROM sqlite_master WHERE name = 'entries'").fetchone()[0]
        size = db.execute("PRAGMA page_size").fetchone()[0]
    db.close()
    raw[(root - 1) * size : root * size] = b"\x07" * size
    app_state.db_path.write_bytes(raw)
    reply = client.post("/backups/restore", json={"name": name})
    assert reply.status_code == 200, reply.text
    assert len(client.get("/entries?limit=100").json()) == 40
    kept = list(app_state.data_dir.glob("tessellate.db.damaged*"))
    assert bytes(raw) in [path.read_bytes() for path in kept], "the damaged file is kept beside it"
