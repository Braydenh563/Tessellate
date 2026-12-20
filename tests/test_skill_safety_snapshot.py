"""L-chat-832: a skill run that can write takes one silent snapshot first, kept a short window."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timedelta, timezone

from tessellate.ai import skill_runner
from tessellate.core import backup
from tests._clock import pin_clock

NOW = datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc)


def _db(tmp_path):
    path = tmp_path / "t.db"
    con = sqlite3.connect(path)
    con.execute("create table notes (id integer)")
    con.execute("insert into notes values (1)")
    con.commit()
    con.close()
    return path


def test_one_snapshot_then_none_inside_the_gap(tmp_path, monkeypatch):
    pin_clock(monkeypatch, NOW)
    db = _db(tmp_path)
    first = backup.skill_snapshot(db, tmp_path)
    assert first is not None and first.exists()
    os.utime(first, (NOW.timestamp(), NOW.timestamp()))  # the pinned clock, not the file system's
    assert backup.list_backups(tmp_path)[0]["origin_words"] == "Before a skill run"
    assert backup.skill_snapshot(db, tmp_path) is None  # the same hour: the first still covers it
    assert len(backup.backup_files(tmp_path)) == 1


def test_a_skill_snapshot_expires_after_its_window_but_other_backups_stay(tmp_path, monkeypatch):
    pin_clock(monkeypatch, NOW)
    db = _db(tmp_path)
    kept = backup.backup_now(db, tmp_path, origin="manual")
    snap = backup.skill_snapshot(db, tmp_path)
    old = (NOW - timedelta(hours=backup.SKILL_SNAPSHOT_HOURS + 1)).timestamp()
    os.utime(snap, (old, old))
    os.utime(kept, (old, old))
    backup.prune(tmp_path, 10)
    assert not snap.exists() and not backup._record_path(snap).exists()
    assert kept.exists()


def test_a_failed_snapshot_never_fails_the_run(tmp_path, monkeypatch):
    pin_clock(monkeypatch, NOW)
    assert backup.skill_snapshot(tmp_path / "missing.db", tmp_path) is None


def test_only_a_skill_that_can_write_is_snapshotted():
    assert skill_runner._can_write({"tools": ["edit_note"]})
    assert skill_runner._can_write({})  # no allowlist: the whole registry
    assert not skill_runner._can_write({"tools": ["search_notes", "count_notes"]})
