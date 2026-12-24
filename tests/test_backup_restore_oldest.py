"""Restoring the oldest backup at the retention count (L-general-446, 455).

The pre-restore safety copy used to be taken first, and its prune deleted
the very backup being restored when that was the oldest one kept; the
restore then opened the missing path, created it empty, and refused.
"""
import sqlite3

from tessellate.core import backup


def _db(path, value):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE IF NOT EXISTS t (v TEXT)")
    for table in backup.NOTEBOOK_TABLES:
        con.execute(f"CREATE TABLE IF NOT EXISTS {table} (id INTEGER)")
    con.execute("DELETE FROM t")
    con.execute("INSERT INTO t VALUES (?)", (value,))
    con.commit()
    con.close()


def _value(path):
    with backup.readable(path) as plain:
        con = sqlite3.connect(plain)
        try:
            return con.execute("SELECT v FROM t").fetchone()[0]
        finally:
            con.close()


def test_restoring_the_oldest_backup_at_the_retention_count_keeps_it(tmp_path):
    db = tmp_path / "tessellate.db"
    for n in range(3):
        _db(db, f"v{n}")
        backup.backup_now(db, tmp_path, keep=3)
    files = backup.backup_files(tmp_path)
    assert len(files) == 3
    oldest = files[-1]
    assert _value(oldest) == "v0"
    _db(db, "live")

    backup.restore_file(oldest, db, tmp_path, keep=3)

    assert _value(db) == "v0"
    assert not any(p.stat().st_size == 0 for p in backup.backup_files(tmp_path))


def test_a_missing_source_is_an_error_not_a_new_empty_file(tmp_path):
    db = tmp_path / "tessellate.db"
    _db(db, "live")
    gone = tmp_path / "backups" / "tessellate-missing.db"
    gone.parent.mkdir(exist_ok=True)
    try:
        backup.restore_file(gone, db, tmp_path, keep=3)
    except (sqlite3.Error, ValueError):
        pass
    else:
        raise AssertionError("a missing backup restored")
    assert not gone.exists()
    assert _value(db) == "live"


def test_the_old_wal_is_gone_before_the_swap(tmp_path, monkeypatch):
    db = tmp_path / "tessellate.db"
    _db(db, "v0")
    backup.backup_now(db, tmp_path, keep=3)
    src = backup.backup_files(tmp_path)[0]
    wal = tmp_path / "tessellate.db-wal"
    seen = []
    real = backup.os.replace
    real_backup = backup.backup_now

    def backup_then_wal(*a, **k):
        out = real_backup(*a, **k)
        wal.write_bytes(b"stale")
        return out

    monkeypatch.setattr(backup, "backup_now", backup_then_wal)

    def spy(a, b):
        if str(b) == str(db):
            seen.append(wal.exists())
        return real(a, b)

    monkeypatch.setattr(backup.os, "replace", spy)
    backup.restore_file(src, db, tmp_path, keep=3)
    assert seen == [False]


def test_a_database_that_is_not_a_notebook_is_refused(tmp_path):
    """L-general-459: any SQLite file with a table used to pass."""
    db = tmp_path / "tessellate.db"
    _db(db, "live")
    other = tmp_path / "other.db"
    con = sqlite3.connect(other)
    con.execute("CREATE TABLE photos (id INTEGER)")
    con.commit()
    con.close()
    try:
        backup.restore_file(other, db, tmp_path, keep=3)
    except ValueError as error:
        assert "not a Tessellate notebook" in str(error)
    else:
        raise AssertionError("a non-notebook database was restored")
    assert _value(db) == "live"
