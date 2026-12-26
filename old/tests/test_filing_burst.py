"""A burst of notes saved while the model is busy still reaches the model (L-general-871).

Notes saved while the model is stalled or every slot is taken used to settle by
words (or nothing) for good: `retry_stand_ins` only looked at the stand-ins a
closed app left. Now such a note stands in, and one bounded, deduplicated pass
asks the model again, one note at a time, when it frees up. Fake transport and
a pinned clock (CLAUDE.md section 4 and 8): real inference is unverified.
"""

import time
from datetime import timedelta

import pytest

from tests._clock import SUITE_NOW, pin_clock

from tessellate.ai import janitor
from tessellate.core import deps, model_gate
from tessellate.entry import filing_retry, manager

BURST = ("milk and eggs from the shop", "more shopping: bread", "shopping list for friday")


def _burst(client, fake):
    deps.override_ai(ollama=fake)
    client.post("/entries", json={"content": "old shopping note", "category": "Shopping"})
    janitor._stall_set(fake, time.monotonic() + 600)  # the model is busy with an earlier note
    ids = [client.post("/entries", json={"content": text, "defer_filing": True}).json()["id"] for text in BURST]
    for entry_id in ids:
        for _ in range(200):
            if client.get(f"/entries/{entry_id}/filing").json()["filing_state"] != "pending":
                break
            time.sleep(0.05)
    return ids


@pytest.fixture()
def by_hand(monkeypatch):
    """These tests run each retry pass themselves and count its asks. The burst queues a pass of its own on the job
    thread, which started about 10 ms before the test's first: on a loaded machine it ran beside it and spent the
    same attempts ("assert 0 == 3"). That the burst queues one is the last test's to check."""
    monkeypatch.setattr(filing_retry, "queue", lambda: None)


def _states(client, ids):
    got = [client.get(f"/entries/{i}/filing").json() for i in ids]
    return [(g["filing_state"], g["category"]) for g in got]


def test_a_burst_saved_while_the_model_is_busy_is_asked_again_when_it_frees_up(client, monkeypatch, by_hand):
    from tests.fakes import FakeOllama

    pin_clock(monkeypatch, SUITE_NOW)
    fake = FakeOllama(running=True)
    ids = _burst(client, fake)
    assert [s for s, _ in _states(client, ids)] == [manager.STAND_IN] * 3
    janitor._stall_set(fake, None)  # the model is free again
    assert filing_retry.retry_stand_ins() == 3
    assert _states(client, ids) == [("auto", "Shopping")] * 3
    assert filing_retry.retry_stand_ins() == 0  # settled notes are not asked twice


def test_the_retry_skips_a_model_that_is_still_stalled_without_spending_an_attempt(client, monkeypatch, by_hand):
    from tests.fakes import FakeOllama

    pin_clock(monkeypatch, SUITE_NOW)
    fake = FakeOllama(running=True)
    ids = _burst(client, fake)
    asked = len(fake.chat_calls)
    for _ in range(filing_retry.RETRY_ATTEMPTS + 2):
        assert filing_retry.retry_stand_ins() == 0
    assert len(fake.chat_calls) == asked
    assert [s for s, _ in _states(client, ids)] == [manager.STAND_IN] * 3


def test_a_model_that_never_helps_is_asked_a_bounded_number_of_times_then_the_words_stand(client, monkeypatch, by_hand):
    from tests.fakes import FakeOllama

    pin_clock(monkeypatch, SUITE_NOW)
    fake = FakeOllama(running=True)
    ids = _burst(client, fake)
    janitor._stall_set(fake, None)
    fake.running = False  # asked, but nothing answers: not a model answer
    for _ in range(filing_retry.RETRY_ATTEMPTS):
        assert filing_retry.retry_stand_ins() == 3
    assert filing_retry.retry_stand_ins() == 0
    assert all(state != manager.STAND_IN for state, _ in _states(client, ids))


def test_a_stand_in_past_its_deadline_settles_to_its_words_answer_unasked(client, monkeypatch, by_hand):
    from tests.fakes import FakeOllama

    pin_clock(monkeypatch, SUITE_NOW)
    fake = FakeOllama(running=True)
    ids = _burst(client, fake)
    janitor._stall_set(fake, None)
    asked = len(fake.chat_calls)
    pin_clock(monkeypatch, SUITE_NOW + filing_retry.STAND_IN_DEADLINE + timedelta(seconds=1))
    assert filing_retry.retry_stand_ins() == 0
    assert len(fake.chat_calls) == asked
    assert all(state != manager.STAND_IN for state, _ in _states(client, ids))


def test_every_stand_in_asks_for_the_one_deduplicated_retry_job(client, monkeypatch):
    from tests.fakes import FakeOllama

    pin_clock(monkeypatch, SUITE_NOW)
    queued = []
    real = filing_retry.jobs.enqueue
    monkeypatch.setattr(filing_retry.jobs, "enqueue", lambda *a, **k: queued.append(k.get("dedupe_key")) or real(*a, **k))
    _burst(client, FakeOllama(running=True))
    # Every retry job carries the one key, so the queue keeps one of them.
    assert queued.count(filing_retry.DEDUPE_KEY) >= 1


def test_a_cut_retry_keeps_its_try_and_queues_itself_again(client, monkeypatch):
    from tests.fakes import FakeOllama

    pin_clock(monkeypatch, SUITE_NOW)
    fake = FakeOllama(running=True)
    ids = _burst(client, fake)
    janitor._stall_set(fake, None)
    timers = []
    monkeypatch.setattr(filing_retry.jobs, "timer", lambda seconds, fn: timers.append(fn))
    monkeypatch.setattr(filing_retry._queue_later, "timer", None)

    def cut(session, entry, workspace_id):
        with model_gate.interactive():  # a person's call arrives mid-ask
            return False

    monkeypatch.setattr(filing_retry, "_ask", cut)
    filing_retry.retry_stand_ins()
    assert filing_retry.queue in timers
    assert set(filing_retry._attempts.values()) <= {0}
    assert [s for s, _ in _states(client, ids)] == [manager.STAND_IN] * 3
