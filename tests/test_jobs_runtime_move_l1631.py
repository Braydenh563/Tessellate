"""The job-runtime move and the jobs table's version and space (L-general-1631).

Timers and pools start from `core/jobs.py` only (`test_job_homes`,
`test_background_registry` hold that line); these check what moved still
behaves, and that a row from a newer app is refused rather than run.
"""

from __future__ import annotations

import threading

import pytest
from sqlalchemy import select

from tessellate.core import jobs, jobstore
from tessellate.core.database import DurableJob
from tessellate.core.database_manager import DatabaseManager
from tests._clock import SUITE_NOW, pin_clock


def noop(n, path):  # noqa: ANN001, ANN201
    pass


@pytest.fixture(autouse=True)
def _kinds(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    monkeypatch.setitem(jobstore.HANDLERS, "test-l1631", f"{__name__}:noop")
    yield
    jobstore.stop()


@pytest.fixture()
def db(tmp_path):
    return DatabaseManager(tmp_path / "jobs.db")


# -- the runtime move ---------------------------------------------------------


def test_a_timer_fires_once_and_is_listed_while_it_runs():
    fired, inside = threading.Event(), []

    def work():
        inside.append([t["name"] for t in jobs.threads()])
        fired.set()

    jobs.timer("l1631-fire", 0.01, work)
    assert fired.wait(5)
    assert "l1631-fire" in inside[0]


def test_a_cancelled_timer_never_runs():
    ran = threading.Event()
    armed = jobs.timer("l1631-cancel", 0.2, ran.set)
    armed.cancel()
    assert not ran.wait(0.5)


def test_map_parallel_runs_every_item_within_the_width():
    seen, live, peak, lock = [], [0], [0], threading.Lock()

    def one(n):
        with lock:
            live[0] += 1
            peak[0] = max(peak[0], live[0])
        threading.Event().wait(0.02)
        with lock:
            live[0] -= 1
            seen.append(n)

    jobs.map_parallel("l1631-map", one, list(range(9)), 3)
    assert sorted(seen) == list(range(9)) and peak[0] <= 3


def test_the_executor_is_bounded_and_named():
    pool = jobs.executor("l1631-pool", 2)
    try:
        assert pool.submit(lambda: threading.current_thread().name).result(5).startswith("l1631-pool")
    finally:
        pool.shutdown()


def test_the_resume_timer_starts_through_the_home(db, monkeypatch):
    started = []
    monkeypatch.setattr(jobstore, "start_timer", lambda name, delay, fn, **kw: started.append((name, delay)))
    jobstore._schedule(5.0, db, lambda *c: None)
    assert started == [("job-resume", 5.0)]


def test_the_home_installs_the_resume_timer():
    assert jobstore.start_timer is jobs.timer


# -- the schema version and the space -----------------------------------------


def _rows(db):
    with db.session() as session:
        return {r.id: r for r in session.scalars(select(DurableJob).order_by(DurableJob.id))}


def test_a_new_row_carries_this_builds_version_and_its_space(db):
    one = jobstore.record("test-l1631", (1, "p"), {}, db=db, workspace_id="work")
    two = jobstore.record("test-l1631", (2, "p"), {}, db=db)
    rows = _rows(db)
    assert (rows[one].schema_version, rows[one].workspace_id) == (jobstore.SCHEMA_VERSION, "work")
    assert rows[two].workspace_id == "default"


def test_a_row_from_a_newer_app_is_not_leased_or_resumed_and_is_left_queued(db):
    job_id = jobstore.record("test-l1631", (1, "p"), {}, db=db)
    with db.session() as session:
        session.get(DurableJob, job_id).schema_version = jobstore.SCHEMA_VERSION + 1
        session.commit()
    assert jobstore.lease(job_id, db=db) is False
    submitted = []
    counts = jobstore.resume(db=db, enqueue=lambda *c: submitted.append(c))
    assert not submitted and counts["resumed"] == 0
    row = _rows(db)[job_id]
    assert row.state == "queued" and row.schema_version == jobstore.SCHEMA_VERSION + 1


def test_an_own_version_row_still_resumes(db):
    jobstore.record("test-l1631", (1, "p"), {}, db=db)
    submitted = []
    assert jobstore.resume(db=db, enqueue=lambda *c: submitted.append(c) or 1)["resumed"] == 1


def test_list_jobs_narrows_to_the_named_space(db):
    jobstore.record("test-l1631", (1, "p"), {}, db=db, workspace_id="work")
    jobstore.record("test-l1631", (2, "p"), {}, db=db, workspace_id="home")
    names = lambda space: [j["id"] for j in jobstore.list_jobs(db, workspace_id=space)]  # noqa: E731
    assert len(names("work")) == 1 and len(names("home")) == 1
    assert len(names(None)) == 2 and len(names("all")) == 2 and names("nowhere") == []


def test_the_jobs_route_reads_the_space_header(client):
    from tessellate.core import deps

    mine = jobstore.record("test-l1631", (1, "p"), {}, db=deps.get_db(), workspace_id="default")
    theirs = jobstore.record("test-l1631", (2, "p"), {}, db=deps.get_db(), workspace_id="elsewhere-l1631")
    ids = lambda **h: {j["id"] for j in client.get("/jobs", **h).json()["jobs"]}  # noqa: E731
    assert {mine, theirs} <= ids()
    named = ids(headers={"X-Workspace-ID": "default"})
    assert mine in named and theirs not in named
