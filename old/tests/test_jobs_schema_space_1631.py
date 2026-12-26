"""L-general-1631: the jobs table learns which app version wrote a row and
which space it belongs to.

A row written by a newer app (a higher `schema_version`) is left alone by an
older one, never run on arguments it may misread; `/jobs` shows a space its
own jobs and the notebook-wide ones, never another space's. The columns are a
migration with a down path, checked here on a table of the old shape.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select

from tessellate.core import jobstore
from tessellate.core.database import DurableJob
from tessellate.core.database_manager import DatabaseManager
from tests._clock import SUITE_NOW, pin_clock

ROOT = Path(__file__).resolve().parents[1]
BEFORE = "c1f3a5e7b9d2"

OLD_TABLE = (
    "CREATE TABLE jobs (id INTEGER PRIMARY KEY, kind VARCHAR(40) NOT NULL, name VARCHAR(200) NOT NULL, "
    "state VARCHAR(12) NOT NULL, payload TEXT NOT NULL, dedupe_key VARCHAR(300), attempts INTEGER NOT NULL, "
    "owner VARCHAR(64) NOT NULL, lease_until DATETIME, heartbeat DATETIME, result VARCHAR(400) NOT NULL, "
    "error VARCHAR(400) NOT NULL, created_at DATETIME NOT NULL, started_at DATETIME, finished_at DATETIME)"
)


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _config(db_path: Path) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    return config


def _old_database(db: Path) -> None:
    con = sqlite3.connect(db)
    con.execute(OLD_TABLE)
    con.execute(
        "INSERT INTO jobs (kind, name, state, payload, attempts, owner, result, error, created_at) "
        "VALUES ('reindex', 'reindex', 'queued', '{}', 0, '', '', '', '2026-12-01 00:00:00')"
    )
    con.commit()
    con.close()
    command.stamp(_config(db), BEFORE)


def _columns(db: Path) -> set[str]:
    con = sqlite3.connect(db)
    try:
        return {r[1] for r in con.execute("PRAGMA table_info(jobs)")}
    finally:
        con.close()


def test_upgrade_adds_the_columns_and_keeps_an_old_row(tmp_path):
    db = tmp_path / "old.db"
    _old_database(db)
    command.upgrade(_config(db), "head")
    con = sqlite3.connect(db)
    try:
        row = con.execute("SELECT kind, schema_version, workspace_id FROM jobs").fetchone()
    finally:
        con.close()
    assert row == ("reindex", 1, None)


def test_downgrade_drops_them_and_keeps_the_row(tmp_path):
    db = tmp_path / "round.db"
    _old_database(db)
    command.upgrade(_config(db), "head")
    command.downgrade(_config(db), BEFORE)
    assert not {"schema_version", "workspace_id"} & _columns(db)
    con = sqlite3.connect(db)
    try:
        assert con.execute("SELECT kind FROM jobs").fetchone() == ("reindex",)
    finally:
        con.close()


@pytest.fixture()
def db(tmp_path):
    return DatabaseManager(tmp_path / "jobs.db")


def remember(n):  # noqa: ANN001, ANN201
    return n


def file_in(entry_id, workspace_id):  # noqa: ANN001, ANN201
    return entry_id, workspace_id


@pytest.fixture()
def kinds(monkeypatch):
    monkeypatch.setitem(jobstore.HANDLERS, "t-plain", f"{__name__}:remember")
    monkeypatch.setitem(jobstore.HANDLERS, "t-space", f"{__name__}:file_in")


def _row(db, job_id):  # noqa: ANN001, ANN202
    with db.session() as session:
        return session.scalars(select(DurableJob).where(DurableJob.id == job_id)).one()


def test_a_row_carries_this_version_and_the_space_its_arguments_name(db, kinds):
    plain = jobstore.record("t-plain", (1,), {}, db=db)
    spaced = jobstore.record("t-space", (7, "work"), {}, db=db)
    by_name = jobstore.record("t-space", (8,), {"workspace_id": "home"}, db=db)
    assert _row(db, plain).schema_version == jobstore.SCHEMA_VERSION
    assert _row(db, plain).workspace_id is None
    assert _row(db, spaced).workspace_id == "work"
    assert _row(db, by_name).workspace_id == "home"


def test_a_row_from_a_newer_app_is_left_alone_not_run(db, kinds):
    newer = jobstore.record("t-plain", (1,), {}, db=db)
    ours = jobstore.record("t-plain", (2,), {}, db=db)
    with db.session() as session:
        session.get(DurableJob, newer).schema_version = jobstore.SCHEMA_VERSION + 1
        session.commit()
    started = []
    counts = jobstore.resume(db=db, enqueue=lambda kind, func, args, *rest: started.append(args))
    assert started == [(2,)]
    assert counts["newer"] == 1
    assert _row(db, newer).state == "queued"
    assert _row(db, newer).error == ""
    assert _row(db, ours).state == "queued"


def test_a_space_lists_its_own_and_the_notebook_wide_jobs_only(db, kinds):
    wide = jobstore.record("t-plain", (1,), {}, db=db)
    work = jobstore.record("t-space", (7, "work"), {}, db=db)
    home = jobstore.record("t-space", (8, "home"), {}, db=db)
    ids = lambda space: {row["id"] for row in jobstore.list_jobs(db, workspace=space)}  # noqa: E731
    assert ids("work") == {wide, work}
    assert ids("home") == {wide, home}
    assert ids(None) == {wide, work, home}
    assert ids("all") == {wide, work, home}
