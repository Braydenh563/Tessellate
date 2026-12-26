"""Backups when the computer's clock was wrong (w-soak-1222, L-general-3307).

A clock that ran ahead and was put right left backups dated in the future.
"Back up now" then answered "saved" and its own prune deleted the new file,
because the names sort by date, and no daily backup was due until the clock
passed the wrong date again: 400 days in the case below.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import timedelta

import pytest

from tessellate.core import backup
from tests._clock import SUITE_NOW, pin_clock


@pytest.fixture()
def notebook(tmp_path):
    path = tmp_path / "tessellate.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE users (id)")
        db.execute("CREATE TABLE entries (id, content)")
        db.execute("INSERT INTO entries VALUES (1, 'a line')")
    db.close()
    return path


def _take(path, when, monkeypatch, keep=3, **more):
    pin_clock(monkeypatch, when)
    made = backup.backup_now(path, path.parent, keep, **more)
    if made.exists():
        os.utime(made, (when.timestamp(), when.timestamp()))
    return made


def test_a_backup_made_after_the_clock_went_back_is_kept_and_is_the_newest(notebook, monkeypatch):
    ahead = SUITE_NOW + timedelta(days=400)
    old = [_take(notebook, ahead + timedelta(minutes=n), monkeypatch) for n in range(3)]
    new = [_take(notebook, SUITE_NOW + timedelta(minutes=n), monkeypatch) for n in range(2)]
    listed = [row["name"] for row in backup.list_backups(notebook.parent)]
    assert listed == [new[1].name, new[0].name, old[2].name]
    assert backup.list_backups(notebook.parent)[0]["created_at"].startswith("2026-08-01"), "the row says the real day"


def test_the_daily_backup_is_due_when_the_newest_is_dated_in_the_future(notebook, monkeypatch):
    _take(notebook, SUITE_NOW + timedelta(days=400), monkeypatch)
    pin_clock(monkeypatch, SUITE_NOW)
    assert backup.backup_is_due(notebook, notebook.parent)
    _take(notebook, SUITE_NOW, monkeypatch)
    assert not backup.backup_is_due(notebook, notebook.parent)


def test_a_few_minutes_ahead_is_not_a_wrong_clock(notebook, monkeypatch):
    _take(notebook, SUITE_NOW + timedelta(minutes=4), monkeypatch)
    pin_clock(monkeypatch, SUITE_NOW)
    assert not backup.backup_is_due(notebook, notebook.parent)


def test_a_skill_run_is_still_copied_before_when_the_last_copy_is_dated_ahead(notebook, monkeypatch):
    _take(notebook, SUITE_NOW + timedelta(days=30), monkeypatch, origin="skill")
    pin_clock(monkeypatch, SUITE_NOW)
    assert backup.skill_snapshot(notebook, notebook.parent) is not None


def test_a_half_made_file_dated_ahead_is_swept(notebook, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    stray = backup.backups_dir(notebook.parent) / "tessellate-20270905-120000.db.gz.partial"
    stray.write_bytes(b"half")
    ahead = (SUITE_NOW + timedelta(days=30)).timestamp()
    os.utime(stray, (ahead, ahead))
    backup.prune(notebook.parent, 3)
    assert not stray.exists()
