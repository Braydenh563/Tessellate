"""L-general-5706: a request never waits behind a warm-up.

The owner's Windows log: `/most-opened` 3,003 ms and `/statistics` 3,682 ms right after a start, while the
start-up work ran all at once. Each piece of it now takes `afterunlock.turn()`: one at a time, and none begun
while a request is being answered or has just arrived. Every test here runs on a fake clock or on events."""

from __future__ import annotations

import threading

import pytest

from tessellate.core import afterunlock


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
