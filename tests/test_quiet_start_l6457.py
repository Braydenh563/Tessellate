"""Background model work waits out the app's load (L-general-6457).

Two quiet minutes after sign-in or a page's start, one call at a time, and a
person's call cuts whatever background call is in flight.
"""

from __future__ import annotations

import threading

import pytest

from tessellate.core import activity, deadline, model_gate
from tessellate.core.activity import StopEvent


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
    inside, second = threading.Event(), threading.Event()
    release = threading.Event()

    def first():
        with deadline.background():
            inside.set()
            release.wait(5)

    def other():
        with deadline.background():
            second.set()

    one = threading.Thread(target=first)
    one.start()
    assert inside.wait(5)
    two = threading.Thread(target=other)
    two.start()
    assert not second.wait(0.3), "the second ran beside the first"
    release.set()
    one.join(5)
    two.join(5)
    assert second.is_set()


def test_background_waits_for_a_persons_call():
    ran = threading.Event()

    def work():
        with deadline.background() as stop:
            if not stop.is_set():
                ran.set()

    with model_gate.interactive():
        thread = threading.Thread(target=work)
        thread.start()
        assert not ran.wait(0.3)
    thread.join(5)
    assert ran.is_set()


def test_a_call_that_gives_up_waiting_is_refused_and_says_so(monkeypatch):
    monkeypatch.setattr(model_gate, "yield_to_interactive", lambda **k: False)
    with model_gate.interactive(), deadline.background() as stop:
        assert stop.is_set() and model_gate.gave_way(stop)


@pytest.mark.parametrize("holder", ["person", "background"])
def test_a_set_stop_flag_ends_the_wait(holder, monkeypatch):
    release, held = threading.Event(), threading.Event()

    def hold():
        with model_gate.interactive() if holder == "person" else deadline.background():
            held.set()
            release.wait(5)

    owner = threading.Thread(target=hold)
    owner.start()
    assert held.wait(5)
    done = threading.Event()
    job = StopEvent()
    monkeypatch.setattr(activity, "current_stop_event", lambda: job)

    def waiter():
        with deadline.background():
            done.set()

    thread = threading.Thread(target=waiter)
    thread.start()
    job.set()
    assert done.wait(2), "a set flag left the thread waiting"
    release.set()
    thread.join(5)
    owner.join(5)


def test_only_the_first_sign_in_starts_the_window(quiet):
    from tessellate.api import routes_auth

    routes_auth._issue_token()
    assert model_gate.quiet_in() == 120.0
    quiet[0] += 100
    routes_auth._issue_token()
    assert model_gate.quiet_in() == 20.0


@pytest.mark.parametrize("path", ["/api/chat", "/api/generate", "/v1/chat/completions"])
def test_any_other_chat_call_cuts_the_background_one(monkeypatch, path):
    from tessellate.ai import provider_http

    seen = []
    monkeypatch.setattr(provider_http, "_send", lambda *a: seen.append(model_gate.busy()))
    with deadline.background() as stop:
        provider_http.post("http://127.0.0.1:1" + path)
        assert not stop.is_set(), "a background call's own request must not cut it"
    ready, release = threading.Event(), threading.Event()
    cut = []

    def work():
        with deadline.background() as other:
            ready.set()
            release.wait(5)
            cut.append(model_gate.gave_way(other))

    thread = threading.Thread(target=work)
    thread.start()
    assert ready.wait(5)
    provider_http.post("http://127.0.0.1:1" + path)
    release.set()
    thread.join(5)
    assert cut == [True] and seen == [False, True]


class _Model:
    """A fake model that records whether it was asked as background work."""

    def __init__(self, cut=False):
        self.asked, self.cut = [], cut

    def chat(self, *a, **k):
        self.asked.append(model_gate.in_background())
        if self.cut:
            with model_gate.interactive():
                raise RuntimeError("cut")
        return {"content": "Good morning."}

    def is_running(self):
        return True


@pytest.mark.parametrize("pressed", [False, True])
def test_greeting_call_is_background_unless_pressed(ai_client, pressed):
    from tessellate.api import routes_insights
    from tessellate.core import deps

    model = _Model()
    routes_insights._ai_greeting(deps.get_config(), model, "morning", {"greeting": "Hi", "punctuation": "."}, pressed)
    assert model.asked == [not pressed]


def test_a_cut_greeting_says_to_ask_again(ai_client):
    from tessellate.api import routes_insights
    from tessellate.core import deps

    body = routes_insights._ai_greeting(deps.get_config(), _Model(cut=True), "morning", {"greeting": "Hi", "punctuation": "."})
    assert body["later"] == 30


def test_a_pressed_greeting_does_not_wait_for_the_window(ai_client, quiet, monkeypatch):
    from tessellate.api import routes_insights
    from tessellate.core import deps

    asked = []
    monkeypatch.setattr(deps.get_ollama(), "is_running", lambda: True)
    monkeypatch.setattr(routes_insights, "_ai_greeting", lambda *a: asked.append(a[4]) or a[3])
    routes_insights._GREETING_FLIGHT.clear()
    model_gate.app_started()
    body = ai_client.get("/insights/greeting?block=morning&rotate=1").json()
    assert asked == [True] and "later" not in body


@pytest.mark.parametrize("window", [True, False])
def test_day_rewording_waits_for_the_window_and_runs_as_background(ai_client, quiet, monkeypatch, window):
    from tessellate.ai import day_digest
    from tessellate.api import chat_turn
    from tessellate.core import deps

    model = _Model()
    monkeypatch.setattr(chat_turn, "model_may_run", lambda: True)
    monkeypatch.setattr(deps, "get_ollama", lambda: model)
    monkeypatch.setattr(day_digest, "compose", lambda *a: {"lines": [{"kind": "count", "text": f"1 thing {window}"}]})
    if window:
        model_gate.app_started()
    body = ai_client.get("/insights/day?refine=1").json()
    assert model.asked == ([] if window else [True])
    assert ("later" in body) is window


def test_followups_run_as_background(ai_client, monkeypatch):
    from tessellate.api import routes_chat_meta
    from tessellate.core import deps

    model = _Model()
    monkeypatch.setattr(deps, "get_ollama", lambda: model)
    monkeypatch.setattr(routes_chat_meta.chat_turn, "save_power", lambda: False)
    ai_client.post("/chat/followups", json={"question": "What is due?", "answer": "The report is due on Friday."})
    assert model.asked == [True]


def test_a_cut_warm_up_is_tried_again(monkeypatch):
    from tessellate.ai import janitor
    from tessellate.api import routes_models
    from tessellate.core import jobs

    timers, ran = [], []

    def warm(*a):
        ran.append(model_gate.in_background())
        with model_gate.interactive():
            pass

    monkeypatch.setattr(janitor, "warm_filing_model", warm)
    monkeypatch.setattr(jobs, "timer", lambda seconds, *a: timers.append(seconds))
    monkeypatch.setattr(routes_models._start_work, "timer", None)
    routes_models._warm_quietly(None, None)
    assert ran == [True] and timers == [model_gate.RETRY_SECONDS]


@pytest.mark.parametrize(("kind", "waits"), [("autonomous", True), ("pass", True), ("ocr", False), ("file-entry", False)])
def test_only_the_apps_own_resumed_work_waits(quiet, monkeypatch, kind, waits):
    from tessellate.core import jobs, jobstore

    ran, timers = [], []
    monkeypatch.setattr(jobstore, "prune", lambda db=None: None)
    monkeypatch.setattr(jobstore, "resume", lambda db=None, enqueue=None: enqueue(kind, None, (), {}, "", None, 1))
    monkeypatch.setattr(jobs, "resubmit", lambda *args: ran.append(args[0]))
    monkeypatch.setattr(jobs, "timer", lambda seconds, fn, *args: timers.append(seconds))
    model_gate.app_started()
    jobs.resume()
    assert (ran, timers) == (([], [120.0]) if waits else ([kind], []))


def test_a_launch_with_no_password_starts_the_window():
    from pathlib import Path

    from tessellate.api import app

    source = Path(app.__file__).read_text(encoding="utf-8")
    assert "if not _has_password():\n        model_gate.app_started()" in source


@pytest.mark.parametrize("why", ["held", "cut"])
def test_a_stand_in_retry_comes_back_by_itself_and_never_waits(monkeypatch, why):
    from tessellate.entry import filing_retry

    timers = []
    monkeypatch.setattr(filing_retry.jobs, "timer", lambda seconds, fn: timers.append((seconds, fn)))
    monkeypatch.setattr(filing_retry.janitor, "_stalled", lambda client: False)
    monkeypatch.setattr(filing_retry.deps, "get_ollama", lambda: None)
    monkeypatch.setattr(filing_retry, "_waiting", lambda: [("default", 1)])
    monkeypatch.setattr(filing_retry, "_expired", lambda *a: False)
    monkeypatch.setattr(filing_retry._queue_later, "timer", None)
    asked = []
    monkeypatch.setattr(filing_retry, "_retry_one", lambda *a: asked.append(a) or filing_retry._queue_later() or 1)
    monkeypatch.setattr(model_gate, "taken", lambda: why == "held")
    filing_retry.retry_stand_ins()
    assert bool(asked) == (why == "cut")
    assert timers == [(model_gate.RETRY_SECONDS, filing_retry.queue)]


def test_a_streamed_call_stays_in_flight_until_its_body_is_closed(monkeypatch):
    from tessellate.ai import provider_http

    def unread(*a):
        response = provider_http.Response()
        response._content_consumed = True  # no socket behind this one
        return response

    monkeypatch.setattr(provider_http, "_send", unread)
    with provider_http.post("http://127.0.0.1:1/api/chat", stream=True):
        assert model_gate.busy(), "the headers arriving must not end the call"
    assert not model_gate.busy()
    provider_http.post("http://127.0.0.1:1/api/chat", stream=True)  # dropped unread
    assert not model_gate.busy()
