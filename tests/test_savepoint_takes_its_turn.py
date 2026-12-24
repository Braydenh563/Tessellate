"""A savepoint opens as a write, so another job's save cannot refuse the one inside it.

SQLite opens a savepoint as a read. The rows read inside it fix what it sees, and a commit from another connection
before its first write then answers "database is locked" at once, whatever `busy_timeout` says: an import of a folder
skipped a file that way (CI, 2026-12-23)."""

from __future__ import annotations

import sqlite3

import pytest
from sqlalchemy import event, select

from tessellate.core.database import Category
from tessellate.core.database_manager import DatabaseManager
from tessellate.entry import manager
from tessellate.search import index


@pytest.fixture()
def db(tmp_path):
    made = DatabaseManager(tmp_path / "notes.db")
    yield made
    made.engine.dispose()


def _names(db) -> list[str]:
    with db.session() as session:
        return sorted(session.scalars(select(Category.name)))


def test_another_jobs_save_before_the_insert_does_not_refuse_it(db, tmp_path):
    other = sqlite3.connect(tmp_path / "notes.db", timeout=0, isolation_level=None)
    tried = []

    @event.listens_for(db.engine, "before_cursor_execute")
    def meanwhile(_connection, _cursor, statement, *_rest):
        if statement.startswith("INSERT INTO categories") and not tried:
            tried.append(True)
            try:
                other.execute("PRAGMA user_version = 7")
            except sqlite3.OperationalError:
                tried.append("waits its turn")

    with db.session() as session:
        manager.get_or_create_category(session, "Garden")
        session.commit()
    other.close()
    assert tried == [True, "waits its turn"]
    assert _names(db) == ["Garden"]


def test_a_category_made_in_a_save_that_fails_goes_with_it(db):
    """Released as the outermost savepoint it was committed on its own, before the note it was made for."""
    with db.session() as session:
        manager.get_or_create_category(session, "Garden")
        session.rollback()
    assert _names(db) == []


def test_a_savepoint_inside_a_save_opens_no_second_transaction(db):
    with db.session() as session:
        manager.get_or_create_category(session, "Garden")
        manager.get_or_create_category(session, "Kitchen")
        session.commit()
    assert _names(db) == ["Garden", "Kitchen"]


def test_an_index_write_with_no_save_open_waits_and_lets_the_writer_go(db, tmp_path):
    """Four index rows were left behind while 24 notes were saved at once (CI, 2026-12-23): read, then refused."""
    other = sqlite3.connect(tmp_path / "notes.db", timeout=0, isolation_level=None)
    with db.session() as session:
        connection = session.connection()

        def write():
            connection.exec_driver_sql("SELECT count(*) FROM categories").fetchall()
            with pytest.raises(sqlite3.OperationalError):
                other.execute("PRAGMA user_version = 7")
            connection.exec_driver_sql("INSERT INTO categories (name, workspace_id, created_at) VALUES ('Garden', 'default', '2026-08-01')")

        assert index._whole(connection, write) is True
        other.execute("PRAGMA user_version = 8")  # the writer is free again, before the session ends
    other.close()
    assert _names(db) == ["Garden"]
