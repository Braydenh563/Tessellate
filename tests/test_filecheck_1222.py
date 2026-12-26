"""A fault in the search index is not a damaged notebook (`core/filecheck.py`, L-general-3307).

SQLite 3.44.0 to 3.46.0 says "malformed inverted index" after a note is saved
and filed (its own fault, fixed in 3.46.1): the start said the notebook was
damaged and a restore refused the copy.
"""

from __future__ import annotations

import contextlib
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


def _tear(path, how: str, table: str) -> None:
    """One way a stopped write or a bad disk leaves an index (L-ui-modernisation-3001)."""
    with contextlib.closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        root, size = _page_of(db, f"{table}_data")
        if how == "words":
            db.execute(f"UPDATE {table}_data SET block = substr(block, 1, length(block) / 2) WHERE id > 10")
        elif how == "structure":
            db.execute(f"UPDATE {table}_data SET block = x'deadbeefdeadbeef' WHERE id = 10")
        elif how == "table":
            db.execute("PRAGMA writable_schema = ON")
            db.execute(f"DELETE FROM sqlite_master WHERE name = '{table}_data'")
    if how == "page":
        _overwrite(path, root, size)


def _page_of(db, table: str) -> tuple[int, int]:
    root = db.execute("SELECT rootpage FROM sqlite_master WHERE name = ?", (table,)).fetchone()[0]
    return root, db.execute("PRAGMA page_size").fetchone()[0]


def _overwrite(path, root: int, size: int) -> None:
    raw = bytearray(path.read_bytes())
    raw[(root - 1) * size : root * size] = b"\x07" * size
    path.write_bytes(raw)


def _notes(path) -> list:
    with contextlib.closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT * FROM entries ORDER BY id").fetchall()


TEARS = [(how, table) for how in ("words", "structure", "page", "table") for table in filecheck.FTS_TABLES]


@needs_index_check
@pytest.mark.parametrize(("how", "table"), TEARS)
def test_a_torn_index_is_made_again_at_the_start_and_no_note_is_touched(client, app_state, how, table):
    """Each of these said "Restore the newest backup", which loses the notes since it."""
    for n in range(40):
        client.post("/entries", json={"content": f"marmalade {n} " + " ".join(f"word{n * k % 97}" for k in range(60))})
    deps.get_db().optimize()
    deps.get_db().engine.dispose()
    before = _notes(app_state.db_path)
    _tear(app_state.db_path, how, table)
    backup.forget_boot_check(app_state.db_path)

    said = client.get("/backups/integrity").json()  # the page asks as it opens, before the housekeeping's turn

    assert said["ok"] is True and said["index_mended"] == backup.INDEX_MENDED
    assert _notes(app_state.db_path) == before and len(before) == 40
    with contextlib.closing(sqlite3.connect(app_state.db_path)) as db:
        assert filecheck.check(db, full=True) == ([], [])
        for index in filecheck.FTS_TABLES:
            assert db.execute(f"SELECT count(*) FROM {index} WHERE {index} MATCH 'marmalade'").fetchone() == (40,)
    saved = client.post("/entries", json={"content": "saved after the mend"})
    assert saved.status_code == 201
    found = client.get("/search", params={"q": "mend"}).json()
    assert len(found["hits"]) == 1


@needs_index_check
def test_a_notebook_a_torn_index_stops_from_opening_is_mended_and_opened(client, app_state, monkeypatch):
    """The start writes to the index while it opens, before the housekeeping's check."""
    client.post("/entries", json={"content": "marmalade on toast"})
    deps.get_db().optimize()
    deps.get_db().engine.dispose()
    _tear(app_state.db_path, "page", "search_index")
    backup.forget_boot_check(app_state.db_path)
    real = deps.DatabaseManager
    opened = []

    def opening(path):
        opened.append(path)
        manager = real(path)
        with manager.engine.connect() as connection:  # a start step that has to write a row reads this first
            connection.exec_driver_sql("SELECT count(*) FROM search_index_data").fetchone()
        return manager

    monkeypatch.setattr(deps, "DatabaseManager", opening)
    monkeypatch.setattr(deps, "_db", None)
    deps._init_app_state(app_state.data_dir)
    assert len(opened) == 2
    check = client.get("/backups/integrity").json()
    assert check["index_mended"] == backup.INDEX_MENDED


@needs_index_check
def test_a_note_damaged_beside_the_index_is_still_damage(client, app_state):
    for n in range(40):
        client.post("/entries", json={"content": f"line {n} " + "word " * 60})
    deps.get_db().optimize()
    deps.get_db().engine.dispose()
    with contextlib.closing(sqlite3.connect(app_state.db_path)) as db:
        notes = _page_of(db, "entries")
    _tear(app_state.db_path, "page", "search_index")
    _overwrite(app_state.db_path, *notes)
    raw = app_state.db_path.read_bytes()
    backup.forget_boot_check(app_state.db_path)
    assert backup.check_at_boot(app_state.db_path)["ok"] is False
    assert backup.mend_at_boot(app_state.db_path) is False
    assert app_state.db_path.read_bytes() == raw, "a damaged notebook is left for the restore, not rewritten"


@needs_index_check
def test_one_bad_leaf_of_notes_beside_a_torn_index_writes_nothing(client, app_state):
    """The index's own tear is mendable here, so the repair went on to VACUUM and dropped notes a recovery could read."""
    for n in range(200):
        client.post("/entries", json={"content": f"line {n} " + "word " * 60})
    deps.get_db().optimize()
    deps.get_db().engine.dispose()
    _tear(app_state.db_path, "words", "search_index")
    with contextlib.closing(sqlite3.connect(app_state.db_path)) as db:
        size = _page_of(db, "entries")[1]
    raw = bytearray(app_state.db_path.read_bytes())
    #: A leaf (type 13) that holds note 100's words: its cell count is wrong, the words are all still there.
    at = next(p for p in range(size, len(raw), size) if raw[p] == 13 and b"line 100 word" in raw[p : p + size])
    raw[at + 3 : at + 5] = (2).to_bytes(2, "big")
    app_state.db_path.write_bytes(raw)
    backup.forget_boot_check(app_state.db_path)
    before = backup.check_at_boot(app_state.db_path)
    assert (before["ok"], before["index_ok"]) == (False, False)
    assert backup.mend_at_boot(app_state.db_path) is False
    assert app_state.db_path.read_bytes() == bytes(raw)


@needs_index_check
def test_a_repair_a_full_disk_stops_leaves_search_working(client, app_state, monkeypatch):
    """The tables leave the schema before VACUUM runs, so a VACUUM that failed left no search until a restart."""
    for n in range(40):
        client.post("/entries", json={"content": f"marmalade {n} " + "word " * 60})
    deps.get_db().optimize()
    deps.get_db().engine.dispose()
    before = _notes(app_state.db_path)
    _tear(app_state.db_path, "page", "search_index")
    backup.forget_boot_check(app_state.db_path)

    class Full(sqlite3.Connection):
        def execute(self, sql, *rest):
            if sql == "VACUUM":
                raise sqlite3.OperationalError("database or disk is full")
            return super().execute(sql, *rest)

    real = sqlite3.connect
    with monkeypatch.context() as patch:
        patch.setattr(filecheck.sqlite3, "connect", lambda *a, **k: real(*a, **{**k, "factory": Full}) if k == {"timeout": 5} else real(*a, **k))
        assert client.get("/backups/integrity").status_code == 200

    assert _notes(app_state.db_path) == before
    saved = client.post("/entries", json={"content": "saved after the full disk"})
    assert saved.status_code == 201
    found = client.get("/search", params={"q": "disk"}).json()
    assert len(found["hits"]) == 1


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
    notes = client.get("/entries?limit=100").json()
    assert len(notes) == 40
    kept = list(app_state.data_dir.glob("tessellate.db.damaged*"))
    assert bytes(raw) in [path.read_bytes() for path in kept], "the damaged file is kept beside it"
