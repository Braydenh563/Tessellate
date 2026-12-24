"""The daily backup runs while the app stays open, and a stale one is said (L-general-3307)."""

import os
import threading

import pytest

from tessellate.api import app as app_module
from tessellate.core import backup, daily_backup, jobruns


@pytest.fixture()
def one_note(client, app_state):
    client.post("/entries", json={"content": "a line the owner wrote"})
    return app_state


def _age_backups(app_state, days: float) -> None:
    for path in backup.backup_files(app_state.data_dir):
        at = path.stat().st_mtime - days * 86400
        os.utime(path, (at, at))


def test_a_backup_comes_due_while_the_app_is_open(one_note, monkeypatch):
    daily_backup.run_if_due("start", "at start")
    assert len(backup.backup_files(one_note.data_dir)) == 1
    _age_backups(one_note, 1.1)
    stop = threading.Event()
    waits = iter([False, False, True])
    monkeypatch.setattr(stop, "wait", lambda seconds: next(waits))
    daily_backup._loop(stop)
    assert len(backup.backup_files(one_note.data_dir)) == 2


def test_a_failed_one_is_tried_again_after_an_hour_not_every_tick(monkeypatch):
    tries = []
    monkeypatch.setattr(daily_backup, "run_if_due", lambda why, when: bool(tries.append(1)))
    stop = threading.Event()
    waits = iter([False] * 13 + [True])
    monkeypatch.setattr(stop, "wait", lambda seconds: next(waits))
    daily_backup._loop(stop)
    assert len(tries) == 3


def test_an_old_backup_is_said_only_when_the_daily_one_fails(client, one_note, monkeypatch):
    daily_backup.run_if_due("start", "at start")
    assert client.get("/backups/integrity").json()["stale_backup"] == ""
    _age_backups(one_note, 9)
    assert client.get("/backups/integrity").json()["stale_backup"] == "", "due, and about to be taken"

    def full(*args, **kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(backup, "backup_now", full)
    assert daily_backup.run_if_due("start", "at start") is False
    said = client.get("/backups/integrity").json()["stale_backup"]
    assert said.startswith("The daily backup did not work (No space left on device), and the last good one is 9 days old.")
    assert "Your notes are safe" in said and "press Back up now" in said
    monkeypatch.undo()
    assert daily_backup.run_if_due("start", "at start") is True
    assert client.get("/backups/integrity").json()["stale_backup"] == ""


def test_the_daily_backup_is_taken_before_the_bin_is_purged(one_note, monkeypatch):
    """A clock a year ahead makes the whole bin look expired: the backup made first still holds it."""
    order = []
    monkeypatch.setattr(app_module, "_backup_if_due", lambda: order.append("backup"))
    monkeypatch.setattr(app_module, "_purge_expired_bin_entries", lambda: order.append("purge"))
    app_module._startup_maintenance()
    assert order == ["backup", "purge"]


def test_the_check_is_started_with_the_app_and_stopped_with_it():
    import inspect

    assert 'defer("daily-backup", daily_backup.start)' in inspect.getsource(app_module.create_app)
    assert "backup" in jobruns.KINDS
