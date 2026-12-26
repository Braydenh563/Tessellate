"""A notebook in a folder with a `?`, `%` or `#` in its name is that folder's own (L-general-5506).

Measured before: `q?x` kept its notes in a file called `q` beside it, `50%25` did not open (or opened the notebook in
`50%`), and `a%b` never ran a migration.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest
from sqlalchemy import select
from sqlalchemy.engine import make_url

from tessellate.core import database_url
from tessellate.core.database import Entry
from tessellate.core.database_manager import DatabaseManager, _ensure_alembic_baseline
from tessellate.entry import manager


def _notes(path) -> list[str]:
    with closing(sqlite3.connect(path)) as db:
        return [row[0] for row in db.execute("SELECT content FROM entries ORDER BY id")]


@pytest.mark.parametrize("name", ["q?x", "50%25", "a%b", "a#b", "one=1&two?three", "plain"])
def test_its_notes_are_in_its_own_file_and_it_is_migrated(tmp_path, name):
    folder = tmp_path / name
    folder.mkdir()
    path = folder / "tessellate.db"
    _write(path, "osprey nest")
    _ensure_alembic_baseline(path)  # skipped by the manager under pytest
    assert _notes(path) == ["osprey nest"]
    assert [one.name for one in tmp_path.iterdir()] == [name]
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM alembic_version").fetchone() == (1,)


def _write(path, words: str) -> None:
    book = DatabaseManager(path)
    with book.session() as session:
        manager.create_entry(session, words, "Notes")
        session.commit()
    book.engine.dispose()


def _beside(tmp_path, words: str) -> None:
    """What the older version left for `q?x/tessellate.db`: the notebook in `q`."""
    assert make_url(f"sqlite:///{tmp_path / 'q?x' / 'tessellate.db'}").database == str(tmp_path / "q")
    _write(tmp_path / "q", words)


@pytest.mark.parametrize("touched", [False, True])
def test_the_notes_an_older_version_put_beside_the_folder_are_brought_in(tmp_path, touched):
    folder = tmp_path / "q?x"
    folder.mkdir()
    path = folder / "tessellate.db"
    _beside(tmp_path, "osprey nest")
    if touched:
        path.touch()  # a check at the start opened it by its real name
    for _ in range(2):  # and once: the second start finds its own
        book = DatabaseManager(path)
        with book.session() as session:
            assert session.scalars(select(Entry.content)).all() == ["osprey nest"]
        book.engine.dispose()
    assert sorted(one.name for one in folder.iterdir() if not one.name.endswith(("-wal", "-shm"))) == ["tessellate.db"]


def test_a_notebook_already_there_is_never_written_over(tmp_path):
    folder = tmp_path / "q?x"
    folder.mkdir()
    path = folder / "tessellate.db"
    _write(path, "mine")
    _beside(tmp_path, "older")
    assert database_url.bring_in(path) is False
    assert _notes(path) == ["mine"]
