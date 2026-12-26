"""Characterisation of jobstore.resume beyond test_jobstore's main case (complexity seed L-world-class-916)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from tessellate.core import jobstore
from tessellate.core.database import DurableJob
from tessellate.core.database_manager import DatabaseManager
from tests._clock import SUITE_NOW, pin_clock


def remember_call(n, path):  # noqa: ANN001, ANN201
    pass


@pytest.fixture(autouse=True)
def _kinds(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    monkeypatch.setitem(jobstore.HANDLERS, "test-char", f"{__name__}:remember_call")
    yield
    jobstore.stop()


@pytest.fixture()
def db(tmp_path):
    return DatabaseManager(tmp_path / "jobs.db")


def _rows(db):
    with db.session() as session:
        return {r.id: r for r in session.scalars(select(DurableJob).order_by(DurableJob.id))}


def _set(db, job_id, **values):
    with db.session() as session:
        row = session.get(DurableJob, job_id)
        for key, value in values.items():
            setattr(row, key, value)
        session.commit()


def test_no_db_or_no_enqueue_is_all_zero(db):
    zero = {"resumed": 0, "gave_up": 0, "waiting": 0, "unknown": 0, "newer": 0}
    assert jobstore.resume(db=db, enqueue=None) == zero


def test_this_process_own_running_row_is_left_alone(db):
    own = jobstore.record("test-char", (1, Path("/a")), {}, db=db)
    _set(db, own, state="running", owner=jobstore.OWNER, attempts=1, lease_until=SUITE_NOW - timedelta(seconds=5))
    submitted = []
    counts = jobstore.resume(db=db, enqueue=lambda *c: submitted.append(c))
    assert counts == {"resumed": 0, "gave_up": 0, "waiting": 0, "unknown": 0, "newer": 0} and not submitted
    assert _rows(db)[own].state == "running"


def test_a_naive_lease_in_the_future_waits_and_sets_the_timer(db):
    row = jobstore.record("test-char", (1, Path("/a")), {}, db=db)
    _set(db, row, state="running", owner="x", attempts=1, lease_until=(SUITE_NOW + timedelta(seconds=60)).replace(tzinfo=None))
    counts = jobstore.resume(db=db, enqueue=lambda *c: None)
    assert counts["waiting"] == 1 and counts["resumed"] == 0
    assert jobstore._timer is not None


def test_a_running_row_with_no_lease_is_taken_back(db):
    row = jobstore.record("test-char", (1, Path("/a")), {}, db=db)
    _set(db, row, state="running", owner="x", attempts=1, lease_until=None)
    submitted = []
    resumed = jobstore.resume(db=db, enqueue=lambda *c: submitted.append(c))["resumed"]
    assert resumed == 1
    got = _rows(db)[row]
    assert (got.state, got.owner, got.lease_until) == ("queued", "", None)
    assert submitted[0][0] == "test-char" and submitted[0][6] == row


def test_a_row_that_stopped_too_often_says_how_often(db):
    row = jobstore.record("test-char", (1, Path("/a")), {}, db=db)
    _set(db, row, attempts=jobstore.MAX_ATTEMPTS)
    assert jobstore.resume(db=db, enqueue=lambda *c: None)["gave_up"] == 1
    got = _rows(db)[row]
    assert got.state == "failed" and got.finished_at is not None
    assert got.error == f"Stopped {jobstore.MAX_ATTEMPTS} times before it finished, so it was not tried again."


def test_an_unknown_kind_is_failed_with_its_sentence(db):
    row = jobstore.record("test-char", (1, Path("/a")), {}, db=db)
    _set(db, row, kind="long-gone")
    assert jobstore.resume(db=db, enqueue=lambda *c: None)["unknown"] == 1
    assert _rows(db)[row].error == "This version of the app no longer runs that kind of job."


def test_a_bad_payload_fails_alone_and_the_next_still_runs(db):
    bad = jobstore.record("test-char", (1, Path("/a")), {}, db=db)
    good = jobstore.record("test-char", (2, Path("/b")), {}, db=db)
    _set(db, bad, payload="not json")
    submitted = []
    counts = jobstore.resume(db=db, enqueue=lambda *c: submitted.append(c))
    assert counts["resumed"] == 1 and [c[6] for c in submitted] == [good]
    rows = _rows(db)
    assert rows[bad].state == "failed" and rows[bad].error == "Could not be resumed after the app restarted."
