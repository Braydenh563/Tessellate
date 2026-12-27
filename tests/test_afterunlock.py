"""Launch work waits for the first unlock (INBOX 1492, the owner's lag log:
`/auth/unlock` 5072 ms, `/models/status` 3743 ms): the unlock answer goes
before the search model, the speller, the housekeeping and the resumed jobs
start, and a launch with no password runs them at once as it always did."""

from __future__ import annotations

import threading

import pytest

from tessellate.core import afterunlock, jobs

SHIPPED_QUIET = afterunlock.QUIET_SECONDS


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    monkeypatch.setattr(afterunlock, "SETTLE_SECONDS", 0)
    monkeypatch.setattr(afterunlock, "QUIET_SECONDS", 0)
    monkeypatch.setattr(afterunlock, "_state", {"armed": False, "fired": False})
    monkeypatch.setattr(afterunlock, "_pending", [])
    monkeypatch.setattr(afterunlock, "_again", [])


def test_a_launch_with_no_password_runs_the_work_at_once():
    ran = []
    afterunlock.defer("a", lambda: ran.append("a"))
    assert ran == ["a"] and not afterunlock.armed()


def test_work_is_held_until_a_token_is_issued_and_then_runs_in_order():
    afterunlock.arm()
    ran, done = [], threading.Event()
    afterunlock.defer("a", lambda: ran.append("a"))
    afterunlock.defer("b", lambda: (ran.append("b"), done.set()))
    assert ran == [] and afterunlock.armed()
    afterunlock.fire()
    assert done.wait(2) and ran == ["a", "b"] and not afterunlock.armed()
    afterunlock.fire()  # a second unlock does nothing
    assert ran == ["a", "b"]


def test_a_piece_that_fails_does_not_stop_the_next():
    afterunlock.arm()
    done = threading.Event()

    def boom():
        raise RuntimeError("no")

    afterunlock.defer("boom", boom)
    afterunlock.defer("next", done.set)
    afterunlock.fire()
    assert done.wait(2)


def test_work_deferred_after_the_unlock_runs_at_once():
    afterunlock.arm()
    afterunlock.fire()
    ran = []
    afterunlock.defer("late", lambda: ran.append(1))
    assert ran == [1]


def test_every_token_issue_releases_the_work_and_the_launch_holds_it():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "src" / "tessellate"
    auth = (root / "api" / "routes_auth.py").read_text(encoding="utf-8")
    # Whole function: it grew a request argument and the session's device (b4ba33721, L-general-138).
    start = auth.index("def _issue_token(")
    issue = auth[start : auth.index("\n@router", start)]
    assert "afterunlock.fire()" in issue
    app = (root / "api" / "app.py").read_text(encoding="utf-8")
    for held in ('afterunlock.defer("search-warmup"', 'afterunlock.defer("resume-jobs"', 'afterunlock.defer("maintenance"', 'afterunlock.defer("tidy-warmup"'):
        assert held in app, held
    assert "afterunlock.arm(_has_password())" in app


def test_the_work_waits_for_the_boot_burst_to_end(monkeypatch):
    """Lane LG (the owner's Windows log: `/utilities/units` 3115 ms and
    `/models/status` 4556 ms at boot): a slow machine's burst outlasts the
    fixed settle, so the held work also waits until no request is in flight."""
    monkeypatch.setattr(afterunlock, "QUIET_SECONDS", 0.05)
    monkeypatch.setattr(afterunlock, "QUIET_POLL_SECONDS", 0.01)
    polls = []

    def busy():
        polls.append(1)
        return 2 if len(polls) <= 5 else 0

    monkeypatch.setattr(afterunlock, "_busy", busy)
    afterunlock.arm()
    seen, done = [], threading.Event()
    afterunlock.defer("a", lambda: (seen.append(len(polls)), done.set()))
    afterunlock.fire()
    assert done.wait(2) and seen[0] > 5


def test_a_page_that_never_goes_quiet_does_not_hold_the_work_for_ever(monkeypatch):
    monkeypatch.setattr(afterunlock, "QUIET_SECONDS", 10)
    monkeypatch.setattr(afterunlock, "QUIET_CAP_SECONDS", 0.1)
    monkeypatch.setattr(afterunlock, "QUIET_POLL_SECONDS", 0.01)
    monkeypatch.setattr(afterunlock, "_busy", lambda: 1)
    afterunlock.arm()
    done = threading.Event()
    afterunlock.defer("a", done.set)
    afterunlock.fire()
    assert done.wait(2)


def test_the_pause_between_the_boots_two_waves_is_not_the_end_of_it(monkeypatch):
    """L-general-5706: measured from the unlock, the boot's requests come in two waves, the second at 2.6 to 3.6 s, and
    a gate of one quiet second opened at 2.5: the search model, the warm-ups and the housekeeping met the second."""
    clock = [1.5]
    monkeypatch.setattr(afterunlock, "QUIET_SECONDS", SHIPPED_QUIET)
    monkeypatch.setattr(afterunlock.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(afterunlock.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    monkeypatch.setattr(afterunlock, "_busy", lambda: int(2.6 <= clock[0] <= 2.75 or 3.5 <= clock[0] <= 3.65))
    afterunlock._wait_for_quiet()
    assert 3.65 < clock[0] < 1.5 + afterunlock.QUIET_CAP_SECONDS


def test_launch_work_in_small_pieces_waits_while_a_page_is_answered(monkeypatch):
    """L-general-6751: a warm-up's Python work turned a 16 ms read into a second and more for as long as it ran."""
    answering = [2, 1, 0]
    slept = []
    monkeypatch.setattr(afterunlock, "_busy", lambda: answering.pop(0))
    monkeypatch.setattr(afterunlock.time, "sleep", slept.append)
    clock = [0.0]
    monkeypatch.setattr(afterunlock.time, "monotonic", lambda: clock[0])
    turns = afterunlock.Turns()
    turns.rest()
    assert slept == [], "a piece shorter than its turn goes straight on"
    clock[0] = turns.WORK
    turns.rest()
    assert slept == [turns.REST] * 3 and answering == []


def test_a_page_that_never_ends_does_not_stop_the_launch_work(monkeypatch):
    monkeypatch.setattr(afterunlock, "_busy", lambda: 1)
    clock = [0.0]
    monkeypatch.setattr(afterunlock.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(afterunlock.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    turns = afterunlock.Turns()
    clock[0] = 1.0
    turns.rest()
    assert clock[0] == pytest.approx(1.0 + turns.LONGEST, abs=0.01)


def test_a_later_unlock_does_again_only_what_is_due():
    ran, done, due = [], threading.Event(), [False]
    afterunlock.arm()
    afterunlock.again("reads", lambda: due[0], lambda: (ran.append("reads"), done.set()))
    afterunlock.fire()
    afterunlock.fire()
    assert ran == [], "the first unlock has its own work, and the second found nothing to do"
    due[0] = True
    afterunlock.fire()
    assert done.wait(2) and ran == ["reads"]


def test_gentle_work_starts_with_the_unlock_and_the_rest_still_waits(monkeypatch):
    """L-chat-8503: a question asked in the first seconds waited behind the read of every note's promises, which itself
    waited about four seconds for the page to go quiet."""
    monkeypatch.setattr(afterunlock, "_wait_for_quiet", lambda: ran.append("quiet"))
    afterunlock.arm()
    ran, done = [], threading.Event()
    afterunlock.defer("search", lambda: (ran.append("search"), done.set()))
    afterunlock.defer("reads", lambda: ran.append("reads"), gentle=True)
    assert ran == [], "nothing is read behind the lock screen"
    afterunlock.fire()
    assert done.wait(3) and ran == ["reads", "quiet", "search"]


def test_a_test_starts_with_no_request_behind_it(request) -> None:
    """L-general-7501: the last request's time outlived its test, and the next app start slept out the calm second."""
    import time

    afterunlock.pulse["at"] = time.monotonic()
    request.getfixturevalue("app_state")
    assert not afterunlock.stirring()


def test_launch_work_does_not_wait_for_the_restore_that_waits_for_it(monkeypatch):
    """A restore is a request being answered, and the housekeeping rested 12 s a step for it while it waited 20 s for
    the housekeeping: a backup put back soon after a start was refused."""
    monkeypatch.setitem(afterunlock.pulse, "waiting", 1)
    assert afterunlock.stirring()
    with jobs.pool().held(deadline=0.1):
        assert not afterunlock.stirring()
    assert afterunlock.stirring()
