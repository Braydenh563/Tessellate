"""Calendar events ride on the reminders table (TIMELINE_PLAN 12 rows 7 and 8): the
migration adds kind and end_at (the place and people are the reminder detail's columns), and a
reminder made before it stays a reminder with no end."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config

ROOT = Path(__file__).resolve().parents[1]
BEFORE = "c5a9e2d7b4f1"


def _config(db_path: Path) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    return config


OLD_TABLE = (
    "CREATE TABLE reminders (id INTEGER PRIMARY KEY, entry_id INTEGER, document_id INTEGER, text VARCHAR(500) NOT NULL, "
    "due_at DATETIME NOT NULL, done BOOLEAN, priority VARCHAR(10), recurring VARCHAR(80), alert_minutes INTEGER, "
    "repeat_day INTEGER, description TEXT NOT NULL DEFAULT '', location VARCHAR(200) NOT NULL DEFAULT '', "
    "people TEXT NOT NULL DEFAULT '[]', importance VARCHAR(10) NOT NULL DEFAULT 'normal', "
    "created_at DATETIME, deleted_at DATETIME, done_at DATETIME, workspace_id VARCHAR(40))"
)


def _old_database(db: Path) -> None:
    """A reminders table as the release before this one made it, one row in it, stamped there."""
    con = sqlite3.connect(db)
    con.execute(OLD_TABLE)
    con.execute(
        "INSERT INTO reminders (text, due_at, done, priority, recurring, created_at) "
        "VALUES ('call the dentist', '2026-12-21 09:00:00', 0, 'normal', 'none', '2026-12-01 00:00:00')"
    )
    con.commit()
    con.close()
    command.stamp(_config(db), BEFORE)


def test_upgrade_keeps_a_reminder_and_adds_the_event_columns(tmp_path):
    db = tmp_path / "old.db"
    _old_database(db)
    command.upgrade(_config(db), "head")
    con = sqlite3.connect(db)
    try:
        row = con.execute("SELECT text, kind, end_at, location, people FROM reminders").fetchone()
    finally:
        con.close()
    assert row == ("call the dentist", "reminder", None, "", "[]")


def test_downgrade_drops_them_and_keeps_the_reminder(tmp_path):
    db = tmp_path / "round.db"
    _old_database(db)
    command.upgrade(_config(db), "head")
    con = sqlite3.connect(db)
    con.execute("UPDATE reminders SET kind = 'event'")
    con.commit()
    con.close()
    command.downgrade(_config(db), BEFORE)
    con = sqlite3.connect(db)
    try:
        assert "kind" not in {r[1] for r in con.execute("PRAGMA table_info(reminders)")}
        assert con.execute("SELECT text FROM reminders").fetchone() == ("call the dentist",)
    finally:
        con.close()
