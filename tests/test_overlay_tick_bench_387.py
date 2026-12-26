"""L-ui-modernisation-387: the desktop companion moved laggily (the owner's overlay log: slow ticks of 30 to 122 ms in stand,
warp, act, drift and pressed, "the rest is the engine and the draw"). The slow-tick line now names the engine, the draw and the
present; a headless benchmark drives the runner's tick (engine and draw, no window: the fake host) at the owner's 2560x1504 at
dpi 192 on a fixed clock and keeps the frame's cost under a ratchet.

Measured on this machine (3000 ticks, 60 a second, an act with a prop, flow on): before p50 12.5 ms, p95 31.5 ms, mean 13.6 ms;
after p50 4.4 ms, p95 6.6 ms, mean 4.8 ms. The cold builds (a first pose, a first prop phase) stay in the tail (p99 about 25 ms).
"""
from __future__ import annotations

import itertools
import time
from pathlib import Path

import pytest

from tessellate.core.overlay import props, sprites as sp
from tests.overlay_airborne_reads import runner_at

P95_MS = 25.0  # the brief's line; the measured p95 is a quarter of it
QUEUED = Path("/proc/thread-self/schedstat")


def _queued_ms() -> float:
    """How long this thread has stood ready with no CPU free, by the kernel's own count (0 where it keeps none)."""
    try:
        return int(QUEUED.read_text(encoding="ascii").split()[1]) / 1e6
    except (OSError, IndexError, ValueError):
        return 0.0


def _ticks(r, clock, count: int) -> list[float]:
    """The ms of each of `count` ticks, sorted: the wall clock less the time spent queued for a CPU, which is the other
    tests' processes and not the tick (p95 27.1 ms on one CI leg, L-general-570's shape). Work and waiting (a lock, a
    disk, a sleep) both stay in it, so a tick that waits now and then is still over the line."""
    took = []
    for _ in range(count):
        clock.t += 1 / 60
        queued, began = _queued_ms(), time.perf_counter()
        r._on_event("tick", 0, 0)
        ended = time.perf_counter()
        took.append((ended - began) * 1000.0 - (_queued_ms() - queued))
    return sorted(took)


def _over_budget(took: list[float]) -> str:
    """What is over the line, or an empty string."""
    p95 = took[int(len(took) * 0.95)]
    return "" if p95 < P95_MS else f"p50 {took[len(took) // 2]:.1f} p95 {p95:.1f} ms, line {P95_MS} ms"


def test_tick_benchmark_p95_under_25_ms() -> None:
    r, clock = runner_at(0.0)
    r.host.on_event = None  # the window thread's own ticks would share the counter
    try:
        _ticks(r, clock, 300)  # the cold builds
        over = _over_budget(_ticks(r, clock, 1200))
    finally:
        r.stop()
    assert not over, over


@pytest.mark.parametrize("slow", ["working", "waiting", "waiting now and then"])
def test_a_tick_made_slow_is_over_the_budget(slow: str) -> None:
    r, clock = runner_at(0.0)
    r.host.on_event = None
    tick = r._on_event
    turn = itertools.count()

    def slowed(*args):
        if slow.startswith("waiting"):
            if slow == "waiting" or next(turn) % 5 == 0:
                time.sleep(0.03)
        else:
            until = time.thread_time() + 0.03
            while time.thread_time() < until:
                pass
        return tick(*args)

    r._on_event = slowed
    try:
        assert _over_budget(_ticks(r, clock, 40))
    finally:
        r.stop()


def test_slow_tick_line_splits_engine_draw_present() -> None:
    r, clock = runner_at(0.0)
    r.host.on_event = None
    try:
        ticks = iter(range(100_000))
        r._perf = lambda: next(ticks) * 0.011  # every read of the clock is 11 ms on
        lines = []
        import logging

        log = logging.getLogger("tessellate.core.overlay.runner")
        handler = logging.Handler()
        handler.emit = lambda rec: lines.append(rec.getMessage())  # type: ignore[method-assign]
        log.addHandler(handler)
        level = log.level
        log.setLevel(logging.INFO)
        try:
            for _ in range(30):
                clock.t += 6.0
                r._on_event("tick", 0, 0)
        finally:
            log.removeHandler(handler)
            log.setLevel(level)
    finally:
        r.stop()
    slow = [line for line in lines if "a slow tick" in line]
    assert slow and "engine " in slow[0] and "draw " in slow[0], slow


def test_flowing_frame_reuses_the_prop_layer() -> None:
    """The wisps' flow changes the drawn box's sides and foot every tick; the prop layer is kept by the steadied box,
    so a run of flowing frames builds a handful, not one a tick (the face patch is kept by the head's own pixels)."""
    props.clear_layers()
    for wobble in range(40):
        props.draw(sp.Frame(80, 120, bytes(80 * 120 * 4), box=(20 - wobble % 3, 10, 60 + wobble % 4, 110 + wobble % 2)), ("book", 0, 3), False)
    assert props.layer_count() <= 6, props.layer_count()  # 40 distinct boxes: 4 layers (40 before, capped at 32)
