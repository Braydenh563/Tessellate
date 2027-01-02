"""L-general-5706: a request never waits behind a warm-up.

The owner's Windows log: `/most-opened` 3,003 ms and `/statistics` 3,682 ms right after a start, while the
start-up work ran all at once. Each piece of it now takes `afterunlock.turn()`: one at a time, and none begun
while a request is being answered or has just arrived. Every test here runs on a fake clock or on events."""

from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest

from tessellate.ai import warm_reads
from tessellate.core import afterunlock, jobs


@pytest.fixture
def clock(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(afterunlock.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(afterunlock.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    monkeypatch.setattr(afterunlock, "_busy", lambda: 0)
    monkeypatch.setitem(afterunlock.pulse, "at", 0.0)
    return now


def test_a_piece_of_start_up_work_waits_out_the_last_request(clock):
    afterunlock.pulse["at"] = 99.8
    with afterunlock.turn():
        assert clock[0] >= 99.8 + afterunlock.CALM_SECONDS


def test_it_waits_while_a_request_is_being_answered(clock, monkeypatch):
    monkeypatch.setattr(afterunlock, "_busy", lambda: int(clock[0] < 102))
    with afterunlock.turn():
        assert clock[0] >= 102


def test_a_page_that_never_rests_does_not_hold_it_off_for_ever(clock, monkeypatch):
    monkeypatch.setattr(afterunlock, "_busy", lambda: 1)
    with afterunlock.turn():
        assert clock[0] == pytest.approx(100 + afterunlock.LONGEST_HOLD, abs=0.2)


def test_a_request_that_arrived_is_what_the_search_warm_up_reads_too():
    from tessellate.ai import embeddings

    assert embeddings._pulse is afterunlock.pulse  # one record of the last request


def test_one_piece_of_start_up_work_runs_at_a_time(monkeypatch):
    monkeypatch.setattr(afterunlock, "hold_for_calm", lambda longest=None: None)
    inside, leave, second = threading.Event(), threading.Event(), threading.Event()

    def first():
        with afterunlock.turn():
            inside.set()
            leave.wait(5)

    def other():
        with afterunlock.turn():
            second.set()

    a, b = threading.Thread(target=first), threading.Thread(target=other)
    a.start()
    assert inside.wait(5)
    b.start()
    assert not second.wait(0.05)
    leave.set()
    assert second.wait(5)
    a.join()
    b.join()


def test_every_housekeeping_step_takes_its_own_turn(client, monkeypatch):
    from contextlib import contextmanager

    from tessellate.api import app as app_module

    held, ran = [], []

    @contextmanager
    def turn():
        held.append(1)
        try:
            yield
        finally:
            held.pop()

    monkeypatch.setattr(afterunlock, "turn", turn)
    for name in [n for n in dir(app_module) if n.startswith("_")]:
        if name in ("_check_notebook_file", "_backup_if_due", "_compact_event_log"):
            monkeypatch.setattr(app_module, name, lambda: ran.append(len(held)))
    app_module._startup_maintenance()
    assert ran == [1, 1, 1] and not held


def test_the_spelling_lists_are_built_one_turn_each(monkeypatch):
    from contextlib import contextmanager

    from tessellate.ai import spelling

    turns, built = [], []

    @contextmanager
    def turn():
        turns.append(1)
        yield

    monkeypatch.setattr(afterunlock, "turn", turn)
    for name in ("_index", "_recognised", "_common"):
        monkeypatch.setattr(spelling, name, lambda: built.append(len(turns)))
    monkeypatch.setattr(spelling.variants, "pairs", lambda: built.append(len(turns)))
    spelling._warm()
    assert built == [1, 2, 3, 4]


def test_the_route_warm_up_builds_the_first_screen_first_and_rests_between_modules(monkeypatch):
    from tessellate.api import app as app_module

    host = app_module.create_app(lazy_routes=True).state.lazy_routes
    order, rests = [], []

    def load(indexes):
        for index in indexes:
            order.append(app_module.ROUTER_ROWS[index])
            host.settled[index] = True

    monkeypatch.setattr(host, "load", load)
    pending = host.settled.count(False)
    host.load_all(rest=lambda: rests.append(len(order)), first=app_module.FIRST_SCREEN)
    assert len(rests) == pending and len(order) == len(app_module.ROUTER_ROWS)
    first = set(app_module.FIRST_SCREEN.split())
    early = [bool(first & set(row.segments.split())) for row in order]
    assert early == sorted(early, reverse=True) and early[0] and not early[-1]


def test_a_request_is_served_while_the_route_warm_up_is_parked():
    from fastapi.testclient import TestClient

    from tessellate.api import app as app_module

    app = app_module.create_app(lazy_routes=True)
    parked, release = threading.Event(), threading.Event()

    def rest():
        parked.set()
        release.wait(20)

    warm = threading.Thread(target=app.state.lazy_routes.load_all, kwargs={"rest": rest})
    warm.start()
    try:
        assert parked.wait(5)
        answered = TestClient(app, base_url="http://127.0.0.1").get("/most-opened")
        assert answered.status_code != 404  # its router came in with the request (locked or not, it exists)
        assert not release.is_set() and warm.is_alive()
    finally:
        release.set()
        warm.join(30)


def test_the_word_warm_up_reads_no_note_and_leaves_the_notes_to_the_unlock(monkeypatch):
    from tessellate.ai import warm_reads

    monkeypatch.setitem(warm_reads._DONE, "ran", False)
    warm_reads.warm_code()
    assert warm_reads._DONE["ran"] is False


def test_behind_the_lock_screen_a_piece_waits_only_for_the_answer_and_a_blink(clock, monkeypatch):
    """The lock screen's few requests held the imports a second each, and the first page then paid for them."""
    monkeypatch.setitem(afterunlock._state, "armed", True)
    monkeypatch.setitem(afterunlock._state, "fired", False)
    afterunlock.pulse["at"] = 100.0
    with afterunlock.turn():
        assert 100 + afterunlock.LOCKED_CALM_SECONDS <= clock[0] < 100.3
    monkeypatch.setitem(afterunlock._state, "fired", True)
    afterunlock.pulse["at"] = clock[0]
    began = clock[0]
    with afterunlock.turn():
        assert clock[0] >= began + afterunlock.CALM_SECONDS


def test_a_request_counts_as_waiting_until_its_answer_begins(monkeypatch):
    """The page itself holds no session, so nothing else said it was still being made; a log stream never ends."""
    import asyncio

    from tessellate.api.app_guards import RequestPulse

    monkeypatch.setitem(afterunlock.pulse, "waiting", 0)
    seen = []

    async def streams(scope, receive, send):
        seen.append(afterunlock.pulse["waiting"])
        await send({"type": "http.response.start", "status": 200, "headers": []})
        seen.append(afterunlock.pulse["waiting"])

    async def breaks(scope, receive, send):
        raise RuntimeError("no answer")

    async def send(_message):
        return None

    scope = {"type": "http", "method": "GET", "path": "/x", "headers": [], "client": ("127.0.0.1", 1), "query_string": b""}
    asyncio.run(RequestPulse(streams)(dict(scope), None, send))
    assert seen == [1, 0]
    with pytest.raises(RuntimeError):
        asyncio.run(RequestPulse(breaks)(dict(scope), None, send))
    assert afterunlock.pulse["waiting"] == 0


def test_a_stopped_job_stops_while_it_waits_for_its_turn_too(monkeypatch):
    """Delete everything answered 409 for minutes after a start (security read of 2026-12-27): it stops the start-up jobs,
    and one waiting behind another's turn never heard it, nor one whose reader took the stop for a failure."""
    monkeypatch.setattr(afterunlock, "hold_for_calm", lambda longest=None: None)
    inside, leave, ended = threading.Event(), threading.Event(), threading.Event()

    def first():
        with afterunlock.turn():
            inside.set()
            leave.wait(5)

    def stopped():
        jobs._here.job = SimpleNamespace(cancel=SimpleNamespace(is_set=lambda: True))
        with pytest.raises(jobs.JobStopped), afterunlock.turn():
            pass
        ended.set()

    a, b = threading.Thread(target=first), threading.Thread(target=stopped)
    a.start()
    assert inside.wait(5)
    b.start()
    heard = ended.wait(2)  # with the first one's turn still on
    leave.set()
    a.join()
    b.join()
    assert heard


def test_a_stop_during_one_reading_ends_the_rest():
    def reader(session, turns):
        raise jobs.JobStopped("stopped")

    with pytest.raises(jobs.JobStopped):
        warm_reads._read_with(reader, None, None)
