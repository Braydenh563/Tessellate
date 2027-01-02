"""Two copies of the app on one folder: a save is held against the other copy too (L-general-6552).

A thread lock kept two windows of one copy apart. A second copy (a container beside the desktop app) read the note
between the first one's check and its write, and both saves answered 200.
"""

from __future__ import annotations

import subprocess
import sys
import threading
from pathlib import Path

import pytest

from tessellate.core import deps, save_lock

HOLDS = """
import sys
from pathlib import Path
from tessellate.core import save_lock
save_lock.data_dir_source = lambda: Path(sys.argv[1])
with save_lock.one_save_at_a_time(sys.argv[2], int(sys.argv[3])):
    print("held", flush=True)
    sys.stdin.readline()
"""


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(save_lock, "data_dir_source", lambda: tmp_path)
    return tmp_path


@pytest.fixture
def other_copy(folder):
    running = []

    def hold(kind: str, ident: int):
        run = subprocess.Popen(
            [sys.executable, "-c", HOLDS, str(folder), kind, str(ident)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=Path(__file__).resolve().parents[1] / "src",
        )
        running.append(run)
        assert run.stdout.readline().strip() == "held"
        return run

    yield hold
    for run in running:
        run.kill()
        run.wait()


def _save(kind: str, ident: int) -> tuple[threading.Thread, threading.Event]:
    done = threading.Event()

    def go():
        with save_lock.one_save_at_a_time(kind, ident):
            done.set()

    thread = threading.Thread(target=go)
    thread.start()
    return thread, done


def test_a_save_waits_for_the_other_copys_save_of_the_same_note(other_copy):
    other = other_copy("entry", 7)
    thread, done = _save("entry", 7)
    assert not done.wait(0.4)
    other.stdin.write("\n")
    other.stdin.flush()
    assert done.wait(5)
    thread.join()


def test_a_save_of_anything_else_does_not_wait(other_copy):
    other_copy("entry", 7)
    for kind, ident in (("entry", 8), ("document", 7), ("file", 7)):
        thread, done = _save(kind, ident)
        assert done.wait(2), (kind, ident)
        thread.join()


def test_a_copy_that_dies_in_a_save_holds_nobody_up(other_copy):
    other = other_copy("entry", 7)
    other.kill()
    other.wait()
    thread, done = _save("entry", 7)
    assert done.wait(2)
    thread.join()


def test_a_copy_that_is_stuck_does_not_keep_a_save_from_landing(other_copy, monkeypatch):
    monkeypatch.setattr(save_lock, "WAIT_SECONDS", 0.2)
    other_copy("entry", 7)
    thread, done = _save("entry", 7)
    assert done.wait(3)
    thread.join()


def test_a_folder_that_takes_no_lock_still_saves(monkeypatch, tmp_path):
    monkeypatch.setattr(save_lock, "data_dir_source", lambda: tmp_path / "not here")
    with save_lock.one_save_at_a_time("entry", 1):
        pass


def test_the_app_locks_in_its_own_folder(client):
    made = client.post("/entries", json={"content": "a note"}).json()
    changed = client.put(f"/entries/{made['id']}", json={"content": "a note, changed"})
    assert changed.status_code == 200
    assert (Path(deps.get_config().data_dir) / save_lock.FILE).exists()
