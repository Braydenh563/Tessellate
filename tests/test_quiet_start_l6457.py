"""Background model work waits out the app's load (L-general-6457).

Two quiet minutes after sign-in or a page's start, one call at a time, and a
person's call cuts whatever background call is in flight.
"""

from __future__ import annotations

import threading

import pytest

from tessellate.core import deadline, model_gate


@pytest.fixture
def quiet(monkeypatch):
    """The window the suite switches off (conftest), back on at a fixed clock."""
    now = [1000.0]
    monkeypatch.setattr(model_gate, "QUIET_SECONDS", 120.0)
    monkeypatch.setattr(model_gate, "_clock", lambda: now[0])
    monkeypatch.setattr(model_gate, "_started_at", None)
    return now


def test_the_window_runs_from_the_start_and_ends(quiet):
    assert model_gate.quiet_in() == 0.0
    model_gate.app_started()
    assert model_gate.quiet_in() == 120.0
    quiet[0] += 119
    assert model_gate.quiet_in() == 1.0
    quiet[0] += 1
    assert model_gate.quiet_in() == 0.0


def test_a_persons_call_cuts_the_background_call_in_flight():
    with deadline.background():
        stop = deadline.current()
        assert stop is not None and not stop.is_set()
        with model_gate.interactive():
            assert stop.is_set()


def test_background_calls_run_one_at_a_time():
    running, most = [0], [0]
    lock = threading.Lock()
    release = threading.Event()

    def work():
        with deadline.background():
            with lock:
                running[0] += 1
                most[0] = max(most[0], running[0])
            release.wait(0.2)
            with lock:
                running[0] -= 1

    threads = [threading.Thread(target=work) for _ in range(3)]
    for t in threads:
        t.start()
    release.set()
    for t in threads:
        t.join(5)
    assert most[0] == 1


def test_greeting_in_the_window_asks_no_model_and_says_when(ai_client, quiet, monkeypatch):
    from tessellate.api import routes_insights

    asked = []
    monkeypatch.setattr(routes_insights, "_ai_greeting", lambda *a: asked.append(1) or a[-1])
    model_gate.app_started()
    body = ai_client.get("/insights/greeting?block=morning").json()
    assert asked == [] and body["later"] == 120
    quiet[0] += 121
    routes_insights._GREETING_FLIGHT.clear()
    later = ai_client.get("/insights/greeting?block=morning").json()
    assert "later" not in later
    assert asked == [1]


def test_warm_up_and_stand_ins_wait_for_the_window(ai_client, quiet, monkeypatch):
    from tessellate.core import deps, jobs
    from tessellate.entry import filing_retry

    queued, timers = [], []
    monkeypatch.setattr(deps.get_ollama(), "is_running", lambda: True)
    monkeypatch.setattr(filing_retry, "stand_ins_waiting", lambda: True)
    monkeypatch.setattr(jobs, "enqueue", lambda kind, *a, **k: queued.append(kind))

    class Timer:
        def cancel(self):
            pass

    monkeypatch.setattr(jobs, "timer", lambda seconds, fn, *a: timers.append((seconds, fn, a)) or Timer())
    answer = ai_client.post("/models/warm-filing").json()
    assert answer["warming"] is True
    assert queued == [] and [t[0] for t in timers] == [120.0]
    _, fn, args = timers[0]
    fn(*args)
    assert queued == ["warm-filing", "file-entry"]
