"""**Words written over do not survive a crash.** A note sealed just before the app died left its old pages in the
write-ahead log, and nothing scrubbed them at the next start."""

from __future__ import annotations

import shutil
import sqlite3

from sqlalchemy import event
from tessellate.core import concurrency
from tessellate.core.database_manager import DatabaseManager


def test_a_start_after_a_crash_empties_the_old_write_ahead_log(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    before = DatabaseManager(live / "notes.db")
    raw = before.engine.raw_connection()
    raw.execute("CREATE TABLE scratch (words TEXT)")
    raw.execute("INSERT INTO scratch VALUES ('Quillfeather')")
    raw.commit()
    raw.execute("UPDATE scratch SET words = 'xxxxxxxxxxxx'")
    raw.commit()
    #: As a crash leaves them: the files copied while the log is still full.
    dead = tmp_path / "dead"
    shutil.copytree(live, dead, ignore=shutil.ignore_patterns("*-shm"))
    raw.close()
    assert b"Quillfeather" in (dead / "notes.db-wal").read_bytes()

    after = DatabaseManager(dead / "notes.db")
    held = [path.name for path in dead.iterdir() if b"Quillfeather" in path.read_bytes()]
    after.engine.dispose()
    before.engine.dispose()
    assert not held


def test_a_reader_holding_the_log_is_said_and_does_not_hold_the_start(tmp_path, caplog):
    manager = DatabaseManager(tmp_path / "notes.db")
    writer = manager.engine.raw_connection()
    writer.execute("CREATE TABLE scratch (words TEXT)")
    writer.commit()
    reader = sqlite3.connect(tmp_path / "notes.db")
    reader.execute("BEGIN")
    reader.execute("SELECT count(*) FROM scratch").fetchone()
    writer.execute("INSERT INTO scratch VALUES ('x')")
    writer.commit()
    writer.close()
    said = []
    event.listen(manager.engine, "before_cursor_execute", lambda conn, cur, statement, *rest: said.append(statement))
    with caplog.at_level("WARNING"):
        manager._scrub_after_crash()
    reader.close()
    with manager.engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA busy_timeout").scalar() == concurrency.WRITE_WAIT_MS
    manager.engine.dispose()
    #: The wait in force at the checkpoint is half a second, not the usual one.
    at = next(i for i, statement in enumerate(said) if "wal_checkpoint" in statement)
    assert said[at - 1] == "PRAGMA busy_timeout=500", said
    assert "write-ahead log" in caplog.text
