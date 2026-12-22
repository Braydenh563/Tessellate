"""**Words written over do not survive a crash.** A note sealed just before the app died left its old pages in the
write-ahead log, and nothing scrubbed them at the next start."""

from __future__ import annotations

import shutil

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
