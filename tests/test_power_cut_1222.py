"""A save is on its way to the disk within a second of its commit (L-general-4758).

Measured with an ext4 image copied while a writer ran, which is what a power
cut leaves: 126 saves in 25 s, none of them in the copy. With the flush, only
the last half second's are missing.
"""

from __future__ import annotations

import inspect
import os
import threading
from pathlib import Path

import pytest

from tessellate.api import app as app_module
from tessellate.core import deps, jobs, sealed_files, wal_flush


@pytest.fixture()
def synced(monkeypatch):
    """The files sent to the disk, by inode, and a mark when one is."""
    seen, real, mark = [], os.fsync, threading.Event()

    def fsync(handle):
        seen.append(os.fstat(handle).st_ino)
        real(handle)
        mark.set()

    monkeypatch.setattr(os, "fsync", fsync)
    seen_mark = (seen, mark)
    return seen_mark


def _log() -> Path:
    return Path(f"{deps.get_config().db_path}-wal")


def test_a_saved_note_is_flushed_without_waiting_for_the_system(client, synced, monkeypatch):
    seen, mark = synced
    monkeypatch.setattr(wal_flush, "WAIT", 0.01)
    monkeypatch.setattr(wal_flush, "_stop", None)
    wal_flush.start(lambda: deps.get_config().db_path)
    try:
        assert any(row["name"] == "wal-flush" and row["stoppable"] for row in jobs.threads())
        mark.clear()
        reply = client.post("/entries", json={"content": "written just before the lights went out"})
        assert reply.status_code == 201
        assert mark.wait(5)
        assert _log().stat().st_ino in seen
    finally:
        wal_flush._end(wal_flush._stop)  # noqa: SLF001


def test_only_a_changed_log_is_sent(client, synced):
    seen, _mark = synced
    client.post("/entries", json={"content": "a note"})
    state = wal_flush.flush(_log(), None)
    assert len(seen) and wal_flush.flush(_log(), state) == state
    count = len(seen)
    wal_flush.flush(_log(), state)
    assert len(seen) == count, "a read's commit costs no trip to the disk"


def test_a_log_that_is_gone_is_no_error(tmp_path):
    assert wal_flush.flush(tmp_path / "none-wal", (1, 2)) == (1, 2)


def test_a_file_is_on_the_disk_before_the_row_that_names_it(tmp_path, synced):
    seen, _mark = synced
    path = tmp_path / "a.pdf"
    sealed_files.append(path, b"%PDF", sealed=False)
    assert seen == [path.stat().st_ino]


def test_the_app_starts_it_as_it_begins_to_serve():
    assert "wal_flush.start(" in inspect.getsource(app_module.create_app)
