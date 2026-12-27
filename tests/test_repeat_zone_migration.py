"""`reminders.repeat_zone` (L-general-8504) reaches a database made before it, by Alembic and by a launch: a kept
reminder stays on the person's own clock (no zone), and a series can then keep one."""

from __future__ import annotations

import sqlite3

from alembic import command

from tessellate.core import database
from tessellate.core.database_manager import DatabaseManager

from tests.test_event_columns_migration import _config

BEFORE = "d4f7b2a9c6e1"


def _older(db) -> None:
    """A whole notebook as the release before made it: today's tables without the column, one repeat in it, stamped."""
    DatabaseManager(db).engine.dispose()
    con = sqlite3.connect(db)
    con.execute("ALTER TABLE reminders DROP COLUMN repeat_zone")
    con.execute("INSERT INTO reminders (text, due_at, done, priority, recurring, description, location, people, importance, created_at, workspace_id, kind) "
                "VALUES ('water the plants', '2027-03-09 09:00:00', 0, 'normal', 'weekly', '', '', '[]', 'normal', '2026-12-01 00:00:00', 'default', 'reminder')")
    con.commit()
    con.close()
    command.stamp(_config(db), BEFORE)


def _row(db):
    con = sqlite3.connect(db)
    try:
        return con.execute("SELECT text, recurring, repeat_zone FROM reminders").fetchone()
    finally:
        con.close()


def test_alembic_adds_the_column_and_keeps_the_repeat(tmp_path):
    db = tmp_path / "old.db"
    _older(db)
    command.upgrade(_config(db), "head")
    assert _row(db) == ("water the plants", "weekly", None)
    command.downgrade(_config(db), BEFORE)
    command.upgrade(_config(db), "head")
    assert _row(db) == ("water the plants", "weekly", None)


def test_a_launch_on_the_older_database_reads_and_keeps_a_zone(tmp_path, monkeypatch):
    #: The launch a person gets: Alembic's own step runs too, which the suite otherwise skips.
    monkeypatch.delenv("PYTEST_CURRENT_TEST")
    db = tmp_path / "old.db"
    _older(db)
    opened = DatabaseManager(db)
    with opened.session() as session:
        reminder, = session.query(database.Reminder).all()
        assert (reminder.recurring, reminder.repeat_zone) == ("weekly", None)
        reminder.repeat_zone = "America/New_York"
        session.commit()
    opened.engine.dispose()
    assert _row(db) == ("water the plants", "weekly", "America/New_York")
