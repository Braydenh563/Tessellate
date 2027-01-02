"""A folder the app cannot write to, or a notebook another program holds, is
said in one sentence at the start, never as a traceback (w-soak-1222)."""

from __future__ import annotations

import errno
import sqlite3
import sys
import threading

import pytest

from tessellate.core import start_check, startup_status


@pytest.fixture()
def notebook(tmp_path):
    with sqlite3.connect(tmp_path / "tessellate.db") as db:
        db.execute("CREATE TABLE entries (id)")
    db.close()
    return tmp_path


def _refusing(code: int):
    def write(_path) -> None:
        raise OSError(code, "refused")

    return write


def test_a_folder_that_takes_a_write_has_nothing_to_say(notebook):
    assert start_check.folder_trouble(notebook) == ""
    assert start_check.held_trouble(notebook / "tessellate.db", wait=0) == ""
    assert [p.name for p in notebook.iterdir()] == ["tessellate.db"], "the probe is taken away again"


@pytest.mark.parametrize(
    ("code", "words"),
    [(errno.ENOSPC, "out of disk space"), (errno.EROFS, "cannot write to its folder"), (errno.EACCES, "cannot write to its folder")],
)
def test_a_full_or_read_only_folder_is_named_with_what_is_safe_and_what_to_do(notebook, monkeypatch, code, words):
    monkeypatch.setattr(start_check, "_probe", _refusing(code))
    said = start_check.folder_trouble(notebook)
    assert words in said
    assert str(notebook) in said
    assert "Your notes are safe" in said
    assert "start Tessellate again" in said


def test_a_notebook_held_for_a_moment_is_waited_for(notebook):
    path = notebook / "tessellate.db"
    other = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
    other.execute("BEGIN IMMEDIATE")
    letting_go = threading.Timer(0.6, lambda: other.execute("ROLLBACK"))
    letting_go.start()
    try:
        assert start_check.held_trouble(path, wait=20) == ""
        assert "another program" in startup_status.get_phase()
    finally:
        letting_go.join()
        other.close()


def test_a_notebook_held_for_good_is_said(notebook):
    path = notebook / "tessellate.db"
    other = sqlite3.connect(path, isolation_level=None)
    other.execute("BEGIN IMMEDIATE")
    try:
        said = start_check.held_trouble(path, wait=0)
    finally:
        other.close()
    assert "Another program is using" in said
    assert "Your notes are safe" in said


def test_the_app_stops_with_the_sentence_and_the_window_is_told_at_once(notebook, monkeypatch):
    from tessellate import __main__ as launcher
    from tessellate.core import deps

    monkeypatch.setattr(start_check, "_probe", _refusing(errno.ENOSPC))
    deps.reset_app_state()
    try:
        with pytest.raises(start_check.CannotOpenError, match="out of disk space"):
            deps.init_app_state(data_dir=notebook)
        assert "out of disk space" in startup_status.get_failure()
        shown = []

        class Window:
            def evaluate_js(self, js):
                shown.append(js)

        assert launcher._wait_for_server_with_progress(Window(), timeout=30) is False
        launcher._say_start_failed(Window())
        assert "out of disk space" in shown[-1]
    finally:
        deps.reset_app_state()
        startup_status.set_phase("Starting…")
    assert startup_status.get_failure() == "", "a later phase clears it"


def test_the_launcher_prints_the_sentence_and_no_traceback(notebook, monkeypatch, capsys):
    from tessellate import __main__ as launcher

    monkeypatch.setenv("TESSELLATE_DATA_DIR", str(notebook))
    monkeypatch.setattr(start_check, "_probe", _refusing(errno.EROFS))
    boxed = []
    monkeypatch.setattr(launcher, "message_box", boxed.append)  # on Windows the real one waits for a press
    with pytest.raises(SystemExit) as stopped:
        launcher._run_server_holding_lock()
    assert stopped.value.code == 1
    assert "cannot write to its folder" in capsys.readouterr().err
    assert all("cannot write to its folder" in words for words in boxed) and len(boxed) == (sys.platform == "win32")
    assert not (notebook / "instance.lock").exists()


def _from_the_future(folder, *changes: str, bare: bool = False) -> None:
    """A notebook stamped by a later build, then changed; `bare` first drops what reads the notes' columns."""
    from tessellate.core import deps

    deps.reset_app_state()
    deps.init_app_state(data_dir=folder)
    deps.reset_app_state()
    with sqlite3.connect(folder / "tessellate.db") as db:
        db.execute("CREATE TABLE IF NOT EXISTS alembic_version (version_num TEXT)")
        db.execute("DELETE FROM alembic_version")
        db.execute("INSERT INTO alembic_version VALUES ('from-the-future')")
        if bare:
            db.execute("DROP VIEW search_rows")
            for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall():
                db.execute(f'DROP TRIGGER "{name}"')
        for change in changes:
            db.execute(change)
    db.close()


def _schema(folder) -> list:
    with sqlite3.connect(folder / "tessellate.db") as db:
        found = db.execute("SELECT name, sql FROM sqlite_master ORDER BY name").fetchall()
    db.close()
    return found


@pytest.mark.parametrize(
    ("changes", "bare"),
    (
        (("ALTER TABLE entries RENAME COLUMN content TO body",), True),
        (("ALTER TABLE entries RENAME TO notes",), True),
        (("ALTER TABLE entries RENAME TO entries_next", "CREATE VIEW entries AS SELECT * FROM entries_next"), False),
    ),
)
def test_a_notebook_from_a_newer_version_is_said_and_left_alone(tmp_path, changes, bare):
    """Going back to an older version after an update: words kept under a name it does not know stop it. It opened,
    with every note reading as nothing. (A search index in a later form is made again, the test below.)"""
    from tessellate.core import deps

    _from_the_future(tmp_path, *changes, bare=bare)
    tables = _schema(tmp_path)
    try:
        with pytest.raises(start_check.CannotOpenError, match="newer Tessellate"):
            deps.init_app_state(data_dir=tmp_path)
        assert startup_status.get_failure() == start_check.NEWER
    finally:
        deps.reset_app_state()
        startup_status.set_phase("Starting…")
    assert _schema(tmp_path) == tables
    assert (tmp_path / "tessellate.db").exists() and not list(tmp_path.glob("*damaged*"))


def test_a_newer_versions_search_index_is_made_again_and_the_notebook_opens(tmp_path):
    from tessellate.core import deps

    _from_the_future(tmp_path, "DROP VIEW search_rows", "DROP TABLE search_docs", "CREATE TABLE search_docs (another_shape TEXT)")
    try:
        deps.init_app_state(data_dir=tmp_path)
        with sqlite3.connect(tmp_path / "tessellate.db") as db:
            assert "ref_id" in {row[1] for row in db.execute("PRAGMA table_info(search_docs)")}
        db.close()
    finally:
        deps.reset_app_state()
        startup_status.set_phase("Starting…")
