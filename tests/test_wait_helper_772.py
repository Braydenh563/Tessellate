"""L-world-class-772: the overlay tests' wait gave up without looking when the waiting thread woke past its deadline.

On CI (3.11 leg 1, 2026-11-29) `wait_for(lambda: r.engine.state == "pressed")` failed although a press takes about
10 ms: a test thread descheduled for the whole 2 s (a loaded worker, a full GC) found the deadline gone on its first
look at the clock and returned False with the condition never read. A wait judges the condition, not how long its
own thread was asleep: it reads the condition once more at the deadline.
"""

from __future__ import annotations

import itertools

from tests import _wait


def test_a_wait_that_wakes_past_its_deadline_still_reads_the_condition(monkeypatch) -> None:
    ticks = itertools.count(0.0, 10.0)  # every look at the clock is 10 s on: the thread was starved
    monkeypatch.setattr(_wait.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(_wait.time, "sleep", lambda _s: None)
    assert _wait.wait_for(lambda: True, 2.0) is True


def test_a_condition_that_never_holds_still_times_out(monkeypatch) -> None:
    ticks = itertools.count(0.0, 0.5)
    monkeypatch.setattr(_wait.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(_wait.time, "sleep", lambda _s: None)
    seen = []

    def never() -> bool:
        seen.append(1)
        return False

    held = _wait.wait_for(never, 2.0)  # called outside the assert, so -O keeps the reads
    assert held is False
    assert len(seen) >= 2  # looked while waiting and once at the deadline


def test_the_overlay_tests_share_this_wait() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parent
    for name in ("test_overlay_runner.py", "test_overlay_host.py", "test_overlay_x11.py", "test_overlay_smooth_1670.py"):
        text = (root / name).read_text(encoding="utf-8")
        assert "def wait_for" not in text, f"{name} keeps its own wait_for (the one that gave up unread)"
        assert "from tests._wait import wait_for" in text, name
