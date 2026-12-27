"""A private note's words are gone from the file, not only from the answers.

SEC-03 (security audit, 2026-10-05): making a note private removed its
search rows logically (`MATCH` found nothing), but FTS5 only writes delete
markers; the segment blobs kept every token until an automerge happened to
rewrite them. So the vocabulary of a private note (a PIN, a place) was
readable with `strings` from the live database, every `POST /backups` copy
and the `GET /export/backup` zip. The repro's own tokens are used here.
"""

from __future__ import annotations

import gzip
import io
import sqlite3
import threading
import zipfile

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from tessellate.core import backup as backup_module, backup_tidy
from tessellate.core import afterunlock, deps, jobs
from tessellate.entry import manager_private, private_files
from tessellate.search import index_store

pytestmark = pytest.mark.usefixtures("open_vault")

SECRET = "# Zebrasecret plan\n\nMy bank PIN is 4417, the spare key is at Quokkatown station."
TOKENS = (b"quokkatown", b"zebrasecret")


def _leaks(raw: bytes) -> list[bytes]:
    lowered = raw.lower()
    return [token for token in TOKENS if token in lowered]


def _with_neighbours(client) -> int:
    # Enough other notes that the private one's tokens share segments with
    # live ones, which is the shape a real notebook has.
    for i in range(12):
        client.post("/entries", json={"content": f"Ordinary note {i} about bread and tea"})
    return client.post("/entries", json={"content": SECRET}).json()["id"]


def _database_bytes() -> bytes:
    data_dir = deps.get_config().data_dir
    raw = b""
    for name in ("tessellate.db", "tessellate.db-wal"):
        path = data_dir / name
        if path.exists():
            raw += path.read_bytes()
    return raw


def test_making_a_note_private_leaves_none_of_its_words_in_the_file(client):
    entry_id = _with_neighbours(client)
    assert _leaks(_database_bytes()), "the test needs the words to be in the file first"
    assert client.post(f"/entries/{entry_id}/privacy", json={"private": True}).status_code == 200
    assert _leaks(_database_bytes()) == []
    # Everything else is still found, and the note itself still opens.
    with sqlite3.connect(deps.get_config().data_dir / "tessellate.db") as db:
        assert db.execute("SELECT count(*) FROM entries_fts WHERE entries_fts MATCH 'bread'").fetchone()[0] == 12
        assert db.execute("SELECT count(*) FROM entries_fts WHERE entries_fts MATCH 'quokkatown'").fetchone()[0] == 0
    assert "Quokkatown" in client.get(f"/entries/{entry_id}").json()["content"]


def test_a_backup_and_the_export_zip_carry_none_of_its_words(client):
    entry_id = _with_neighbours(client)
    client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    made = client.post("/backups")
    assert made.status_code == 201, made.text
    # Backups are gzip-compressed (L-general-1562): the words are looked for in what it holds.
    backups = sorted((deps.get_config().data_dir / "backups").glob("tessellate-*.db.gz"))
    assert backups and _leaks(gzip.decompress(backups[-1].read_bytes())) == []
    exported = client.get("/export/backup")
    assert exported.status_code == 200
    with zipfile.ZipFile(io.BytesIO(exported.content)) as zf:
        assert _leaks(zf.read("tessellate.db")) == []


def test_a_backup_strips_what_an_older_version_left_behind(client, session):
    """A notebook whose note went private before this fix still has the words
    in its segments; the backup copy is cleaned on its way out."""
    entry_id = _with_neighbours(client)
    from tessellate.core.database import Entry

    entry = session.get(Entry, entry_id)
    assert manager_private.set_private(session, entry, True)
    session.commit()  # no scrub: what an older version did
    made = client.post("/backups")
    assert made.status_code == 201
    # The one this request made, by the name it returned: two backups in the
    # same second are `<stamp>.db` and `<stamp>-1.db`, and "-" sorts before
    # ".", so the last name in the folder can be the older copy (seen on CI).
    backup = deps.get_config().data_dir / "backups" / made.json()["name"]
    assert _leaks(gzip.decompress(backup.read_bytes())) == []
    # And the copy is a whole, searchable database.
    with backup_module.readable(backup) as plain, sqlite3.connect(plain) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("SELECT count(*) FROM entries_fts WHERE entries_fts MATCH 'bread'").fetchone()[0] == 12


def _numbered_leaks(raw: bytes, private: range) -> list[int]:
    return [n for n in private if f"secretword{n}zq".encode() in raw]


def _sixty_notes(client) -> list[int]:
    return [
        client.post(
            "/entries",
            json={"content": f"Note {n} about secretword{n}zq and the allotment shed, beans and compost heap {n}."},
        ).json()["id"]
        for n in range(60)
    ]


def test_every_connection_zeroes_what_it_frees():
    with deps.get_db().engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA secure_delete").scalar() == 1


def test_sealing_many_notes_leaves_no_page_of_their_text(client, monkeypatch):
    """Leaf pages freed long before the seal (a split, a filing update) kept
    the text: only the sealing connection zeroed what it freed. An SQLite that keeps a moved
    row's old copy on its page has a job for that, run here once its queue would."""
    from tessellate.api import app as app_module

    app_module._rewrite_old_pages()  # as every start does
    queued = _hold_the_job(monkeypatch)
    ids = _sixty_notes(client)
    for entry_id in ids[::3]:
        sealed = client.post(f"/entries/{entry_id}/privacy", json={"private": True})
        assert sealed.status_code == 200
    assert bool(queued) is backup_tidy.leaves_copies()
    for work in queued[-1:]:
        work()
    assert _numbered_leaks(_database_bytes(), range(0, 60, 3)) == []
    assert not backup_tidy.scrub_owed(deps.get_db().engine)


def _hold_the_job(monkeypatch) -> list:
    """The jobs a seal queues, kept for the test to run."""
    queued = []
    real = jobs.enqueue

    def enqueue(kind, func, *args, **kwargs):
        if kind != "clear-copies":
            return real(kind, func, *args, **kwargs)
        queued.append(lambda: func(*args))
        return 0

    monkeypatch.setattr(jobs, "enqueue", enqueue)
    return queued


def test_a_copy_left_on_a_page_is_cleared_after_the_seal(client, monkeypatch):
    """SQLite before 3.55 leaves a row's old copy in the free room of a page it was moved off, and no `secure_delete`
    clears it (CI, 2026-12-23: one of twenty sealed notes). Planted here, so any SQLite shows it."""
    engine = deps.get_db().engine
    backup_tidy.rewrite_old_pages(engine)
    monkeypatch.setattr(backup_tidy, "SPLITS_CLEARED_FROM", (99,))
    queued = _hold_the_job(monkeypatch)
    _old_leftovers(mark=False)
    first, second = (client.post("/entries", json={"content": f"Boiler note {n}"}).json()["id"] for n in range(2))
    client.post(f"/entries/{first}/privacy", json={"private": True})
    assert b"quokkatown" in _database_bytes() and backup_tidy.scrub_owed(engine)
    assert len(queued) == 1
    queued[0]()
    assert b"quokkatown" not in _database_bytes()
    assert not backup_tidy.scrub_owed(engine) and not backup_tidy.rewrite_due(engine)
    kept = client.get(f"/entries/{second}").json()
    assert kept["content"] == "Boiler note 1"
    with deps.get_db().session() as fresh:
        words = "SELECT search_rows.ref_id FROM search_index JOIN search_rows ON search_rows.rowid = search_index.rowid WHERE search_index MATCH 'boiler'"
        assert fresh.execute(text(words)).scalars().all() == [second]


def test_an_earlier_seals_job_cannot_clear_the_mark_of_the_next(client, monkeypatch):
    """The mark is part of the seal: until that is saved nobody else sees it, and nobody can swap the file."""
    engine = deps.get_db().engine
    backup_tidy.rewrite_old_pages(engine)
    monkeypatch.setattr(backup_tidy, "SPLITS_CLEARED_FROM", (99,))
    _hold_the_job(monkeypatch)
    first, second = (client.post("/entries", json={"content": f"Boiler note {n}"}).json()["id"] for n in range(2))
    client.post(f"/entries/{first}/privacy", json={"private": True})
    path, tried = deps.get_config().data_dir / "tessellate.db", []
    real = private_files.owe_scrub

    def meanwhile(session):
        real(session)
        with sqlite3.connect(path, timeout=0) as other, pytest.raises(sqlite3.OperationalError, match="locked"):
            other.execute("BEGIN IMMEDIATE")
        tried.append(True)

    monkeypatch.setattr(private_files, "owe_scrub", meanwhile)
    sealed = client.post(f"/entries/{second}/privacy", json={"private": True})
    assert sealed.status_code == 200 and tried and backup_tidy.scrub_owed(engine)


def test_a_seal_that_is_taken_back_owes_nothing(app_state):
    engine = deps.get_db().engine
    backup_tidy.rewrite_old_pages(engine)
    with deps.get_db().session() as session:
        backup_tidy.owe_scrub(session.connection())
        session.rollback()
    assert not backup_tidy.scrub_owed(engine)


def test_the_queue_does_the_rewrite(client, monkeypatch):
    """Nothing held here: the job goes through the real pool while the app is used."""
    engine = deps.get_db().engine
    backup_tidy.rewrite_old_pages(engine)
    monkeypatch.setattr(backup_tidy, "SPLITS_CLEARED_FROM", (99,))
    monkeypatch.setattr(backup_tidy, "PAUSE", 0.05)
    _old_leftovers(mark=False)
    made = client.post("/entries", json={"content": "Boiler note"}).json()["id"]
    client.post(f"/entries/{made}/privacy", json={"private": True})
    for _ in range(400):
        if not backup_tidy.scrub_owed(engine) and not jobs.in_flight("clear-copies"):
            break
        threading.Event().wait(0.05)
    assert not backup_tidy.scrub_owed(engine) and b"quokkatown" not in _database_bytes()


def test_a_note_sealed_while_its_job_was_stopped_is_cleared_at_the_next_start(client, monkeypatch):
    from tessellate.api import app as app_module

    engine = deps.get_db().engine
    backup_tidy.rewrite_old_pages(engine)
    monkeypatch.setattr(backup_tidy, "SPLITS_CLEARED_FROM", (99,))
    _hold_the_job(monkeypatch)
    _old_leftovers(mark=False)
    made = client.post("/entries", json={"content": "Boiler note"}).json()["id"]
    client.post(f"/entries/{made}/privacy", json={"private": True})
    assert b"quokkatown" in _database_bytes()
    app_module._rewrite_old_pages()
    assert b"quokkatown" not in _database_bytes() and not backup_tidy.scrub_owed(engine)


def _old_leftovers(mark: bool = True) -> None:
    """What an earlier version left: text on pages it freed without zeroing."""
    with sqlite3.connect(deps.get_config().data_dir / "tessellate.db") as db:
        db.execute("PRAGMA secure_delete=OFF")
        if mark:
            db.execute("PRAGMA application_id=0")
        db.execute("CREATE TABLE scratch (words TEXT)")
        db.executemany("INSERT INTO scratch VALUES (?)", [(f"quokkatown {n} " * 200,) for n in range(40)])
        db.commit()
        db.execute("DROP TABLE scratch")
        db.commit()
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def test_an_older_notebook_is_rewritten_once(app_state):
    from tessellate.api import app as app_module

    deps.get_db()
    _old_leftovers()
    assert b"quokkatown" in _database_bytes()
    app_module._startup_maintenance()
    assert b"quokkatown" not in _database_bytes()
    #: Once: the file is marked, and the next start leaves it alone.
    assert backup_tidy.rewrite_old_pages(deps.get_db().engine) is False


# --- the one rewrite, on a big notebook or a full disk (review 2026-12-22) ----


def _during(monkeypatch, work):
    """Run `work(copy)` in the slow part of the rewrite: its copy taken, not yet put back."""
    whole = backup_module.optimize_fts

    def slow(connection):
        work(connection)
        whole(connection)

    monkeypatch.setattr(backup_module, "optimize_fts", slow)


def _save_beside(words: str) -> None:
    """Another writer with no patience at all: `database is locked` if anybody holds the file."""
    with sqlite3.connect(deps.get_config().data_dir / "tessellate.db", timeout=0) as db:
        db.execute("CREATE TABLE IF NOT EXISTS beside (words TEXT)")
        db.execute("INSERT INTO beside VALUES (?)", (words,))
    db.close()


def _beside() -> list[str]:
    with sqlite3.connect(deps.get_config().data_dir / "tessellate.db") as db:
        return [row[0] for row in db.execute("SELECT words FROM beside ORDER BY rowid")]


def test_the_rewrite_spills_to_disk(app_state, monkeypatch):
    engine = deps.get_db().engine
    seen = []
    _during(monkeypatch, lambda copy: seen.append(copy.execute("PRAGMA temp_store").fetchone()[0]))
    assert backup_tidy.rewrite_old_pages(engine) is True
    assert seen == [1], "the working copy was held in memory"


def test_the_rewrite_stands_aside_while_a_request_waits(app_state, monkeypatch):
    """The first page's reads took three seconds beside it (the owner's lag log, 2026-12-26)."""
    engine = deps.get_db().engine
    monkeypatch.setattr(backup_tidy, "LOOK_EVERY", 50)
    monkeypatch.setitem(afterunlock.pulse, "waiting", 1)
    stood = []

    def rest(seconds):
        stood.extend([seconds] if seconds else [])  # the first try sleeps for none
        if len(stood) == 3:
            afterunlock.pulse["waiting"] = 0  # answered

    monkeypatch.setattr(backup_tidy.time, "sleep", rest)
    assert backup_tidy.rewrite_old_pages(engine) is True
    assert stood == [afterunlock.Turns.REST] * 3


def test_a_page_that_never_stops_asking_only_puts_the_rewrite_off(app_state, monkeypatch):
    engine = deps.get_db().engine
    monkeypatch.setattr(backup_tidy, "LOOK_EVERY", 50)
    monkeypatch.setattr(afterunlock, "LONGEST_HOLD", 0.02)
    monkeypatch.setitem(afterunlock.pulse, "waiting", 1)
    assert backup_tidy.rewrite_old_pages(engine) is True


def test_a_save_during_the_rewrite_lands_and_is_kept(app_state, monkeypatch):
    """The slow part held the write lock: a save waited it out, or failed with "database is locked"."""
    engine = deps.get_db().engine
    _old_leftovers()
    monkeypatch.setattr(backup_tidy, "PAUSE", 0)
    saves = ["first", "second"]
    _during(monkeypatch, lambda copy: saves and _save_beside(saves.pop(0)))
    assert backup_tidy.rewrite_old_pages(engine) is True
    assert _beside() == ["first", "second"]
    assert b"quokkatown" not in _database_bytes()


def test_a_notebook_never_left_alone_is_left_for_the_next_start(app_state, monkeypatch, caplog):
    engine = deps.get_db().engine
    monkeypatch.setattr(backup_tidy, "PAUSE", 0)
    count = iter(range(99))
    _during(monkeypatch, lambda copy: _save_beside(str(next(count))))
    assert backup_tidy.rewrite_old_pages(engine) is False
    assert _beside() == [str(n) for n in range(backup_tidy.TRIES)]
    assert "in use" in caplog.text and backup_tidy.rewrite_due(engine)
    assert not (deps.get_config().data_dir / "tessellate.db.partial").exists()


def test_a_kill_during_the_rewrite_leaves_the_notebook_and_the_next_start_does_it(app_state, monkeypatch):
    engine = deps.get_db().engine
    _old_leftovers()
    _save_beside("kept")

    class Killed(BaseException):
        pass

    def kill(copy):
        raise Killed

    with monkeypatch.context() as patch:
        _during(patch, kill)
        patch.setattr(type(deps.get_config().data_dir), "unlink", lambda self, missing_ok=False: None)
        with pytest.raises(Killed):
            backup_tidy.rewrite_old_pages(engine)
    assert (deps.get_config().data_dir / "tessellate.db.partial").exists()
    assert _beside() == ["kept"] and backup_tidy.rewrite_due(engine)
    assert backup_tidy.rewrite_old_pages(engine) is True
    assert _beside() == ["kept"] and b"quokkatown" not in _database_bytes()
    assert not (deps.get_config().data_dir / "tessellate.db.partial").exists()


# --- the scrub is owed until it is done ----


def _old_sqlite(monkeypatch, session) -> None:
    """An SQLite without a safe `secure-delete`: a sealed note's words stay in the search segments until a merge."""
    monkeypatch.setattr(index_store, "SECURE_DELETE_FROM", (99,))
    for table in ("search_index", "entries_fts"):
        session.execute(text(f"INSERT INTO {table}({table}, rank) VALUES('secure-delete', 0)"))
    session.commit()


def test_a_kill_before_the_scrub_is_made_good_at_the_next_start(client, session, monkeypatch):
    from tessellate.api import app as app_module

    engine = deps.get_db().engine
    backup_tidy.rewrite_old_pages(engine)
    _old_sqlite(monkeypatch, session)
    entry_id = _with_neighbours(client)
    with monkeypatch.context() as patch:
        patch.setattr(manager_private, "scrub_private_leftovers", lambda session: None)  # killed here
        client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    assert _leaks(_database_bytes()), "the test needs the words left behind"
    assert backup_tidy.scrub_owed(engine)
    app_module._rewrite_old_pages()
    assert _leaks(_database_bytes()) == []
    assert not backup_tidy.scrub_owed(engine) and not backup_tidy.rewrite_due(engine)


def test_a_full_disk_after_the_commit_does_not_fail_the_switch(client, session, monkeypatch):
    engine = deps.get_db().engine
    backup_tidy.rewrite_old_pages(engine)
    entry_id = _with_neighbours(client)
    queued = _hold_the_job(monkeypatch)

    def full(connection):
        raise OperationalError("INSERT", {}, sqlite3.OperationalError("database or disk is full"))

    with monkeypatch.context() as patch:
        patch.setattr(backup_module, "optimize_fts", full)
        said = client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    assert said.status_code == 200 and said.json()["is_private"] is True
    assert backup_tidy.scrub_owed(engine), "nothing would do the scrub again"
    with deps.get_db().session() as fresh:
        manager_private.scrub_private_leftovers(fresh)
    for work in queued:  # the rest of it, on an SQLite that leaves copies
        work()
    assert not backup_tidy.scrub_owed(engine)


def test_a_full_disk_skips_the_rewrite_and_says_so(app_state, monkeypatch, caplog):
    import shutil

    engine = deps.get_db().engine
    monkeypatch.setattr(shutil, "disk_usage", lambda path: shutil._ntuple_diskusage(10, 10, 0))
    assert backup_tidy.rewrite_old_pages(engine) is False
    assert "free" in caplog.text
    monkeypatch.undo()
    assert backup_tidy.rewrite_old_pages(engine) is True


def test_a_rewrite_that_failed_is_not_tried_again_at_the_next_start(app_state, monkeypatch):
    engine = deps.get_db().engine
    tries = []

    def fail(copy):
        tries.append(1)
        raise sqlite3.OperationalError("database or disk is full")

    _during(monkeypatch, fail)
    with pytest.raises(Exception, match="disk is full"):
        backup_tidy.rewrite_old_pages(engine)
    assert backup_tidy.rewrite_old_pages(engine) is False
    assert len(tries) == 1


@pytest.mark.skipif(sqlite3.sqlite_version_info < index_store.SECURE_DELETE_FROM, reason="this SQLite's secure-delete damages the index")
def test_deleting_from_the_index_is_itself_enough(client, monkeypatch):
    """FTS5 `secure-delete` takes a row's words out as it is deleted, so nothing
    rests on the merge afterwards finding every segment (review 2026-12-22)."""
    monkeypatch.setattr(backup_module, "optimize_fts", lambda connection: None)
    entry_id = _with_neighbours(client)
    client.post(f"/entries/{entry_id}/privacy", json={"private": True})
    assert _leaks(_database_bytes()) == []


def test_an_older_notebooks_index_is_emptied_and_filled_once(client, session):
    _with_neighbours(client)
    for table in ("search_index", "entries_fts"):
        session.execute(text(f"INSERT INTO {table}({table}, rank) VALUES('secure-delete', 0)"))
    session.execute(text("PRAGMA application_id = 0x54455331"))  # rewritten, but before this
    session.commit()
    before = session.execute(text("SELECT count(*) FROM search_index WHERE search_index MATCH 'bread'")).scalar()
    session.commit()
    engine = deps.get_db().engine
    assert backup_tidy.rewrite_old_pages(engine) is True
    for table in ("search_index", "entries_fts"):
        found = session.execute(text(f"SELECT v FROM {table}_config WHERE k = 'secure-delete'")).scalar()
        assert found == int(sqlite3.sqlite_version_info >= index_store.SECURE_DELETE_FROM), table
    assert session.execute(text("SELECT count(*) FROM search_index WHERE search_index MATCH 'bread'")).scalar() == before == 12
    assert session.execute(text("SELECT count(*) FROM entries_fts WHERE entries_fts MATCH 'bread'")).scalar() == 12
    assert backup_tidy.rewrite_old_pages(engine) is False


def _sound(session):
    for table in ("search_index", "entries_fts"):
        session.execute(text(f"INSERT INTO {table}({table}) VALUES('integrity-check')"))
    said = [row[0] for row in session.execute(text("PRAGMA quick_check"))]
    session.rollback()  # the check is a write to SQLite, and holds the file
    return said


def test_rows_leave_the_index_without_damaging_it(client, session):
    """SQLite 3.43.2 to 3.46.0 damages an FTS5 index with `secure-delete` on: every later backup was refused."""
    for number in range(8):
        entry_id = client.post("/entries", json={"content": f"loaf {number} of rye bread"}).json()["id"]
        client.put(f"/entries/{entry_id}", json={"content": f"loaf {number} of oat cake"})
        if number % 2:
            client.delete(f"/entries/{entry_id}")
    assert _sound(session) == ["ok"]
    made = client.post("/backups")
    assert made.status_code == 201, made.text


def test_an_index_a_bad_sqlite_kept_is_filled_again_at_the_next_start(client, session, monkeypatch):
    _with_neighbours(client)
    monkeypatch.setattr(index_store, "SECURE_DELETE_FROM", (99,))
    for table in ("search_index", "entries_fts"):
        session.execute(text(f"INSERT INTO {table}({table}, rank) VALUES('secure-delete', 1)"))
        session.execute(text(f"DELETE FROM {table}_data WHERE id > 10"))
    session.commit()
    with deps.get_db().engine.begin() as connection:
        for table in ("search_index", "entries_fts"):
            index_store.secure_delete(connection, table)
    assert _sound(session) == ["ok"]
    for table in ("search_index", "entries_fts"):
        assert session.execute(text(f"SELECT v FROM {table}_config WHERE k = 'secure-delete'")).scalar() == 0
        assert session.execute(text(f"SELECT count(*) FROM {table} WHERE {table} MATCH 'bread'")).scalar() == 12


@pytest.mark.parametrize("trouble, remembered", [("database is locked", False), ("database or disk is full", True), ("disk I/O error", True)])
def test_only_a_disk_problem_puts_the_rewrite_off_a_week(client, session, monkeypatch, trouble, remembered):
    session.execute(text("PRAGMA application_id = 0"))
    session.commit()

    def fail(connection):
        raise sqlite3.OperationalError(trouble)

    monkeypatch.setattr(backup_module, "optimize_fts", fail)
    with pytest.raises(sqlite3.OperationalError):
        backup_tidy.rewrite_old_pages(deps.get_db().engine)
    assert (deps.get_config().data_dir / "rewrite-failed").exists() is remembered
