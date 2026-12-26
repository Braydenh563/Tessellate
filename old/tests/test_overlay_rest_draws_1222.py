"""At rest in Calm or Still the desktop companion draws less (L-general-5401): the streams, the tail, the breath and the
idle loop step together, two to four pictures a second (it was seven, and near four asleep), and none is still for a second."""

from __future__ import annotations

import random

import pytest

from tessellate.core.overlay import engine_consts as ec
from tests.test_flow_1683 import make


def _run(lively: str, state: str | None, seed: int, seconds: float = 90.0, pointer=None):
    e, _ = make("masculine")
    e.rng, e.var_rng, e.lively = random.Random(seed), random.Random(seed + 100), lively
    t, last, changes, count, names = 1.0, None, [1.0], 0, []
    if state:
        e._enter(state, t)
    while t < 1.0 + seconds:
        o = e.update(t, pointer=pointer(e) if pointer else None)
        count += 1
        seen = (o.frame, o.flow, o.tail, o.pose, o.fx, o.face, o.x, o.y)
        if seen != last:
            changes.append(t)
            last = seen
        names.append((e._still_here(t), e.tail_layer.name, o.wake_ms))
        t += max(0.03, (o.wake_ms or 1000) / 1000.0)
    return count / seconds, max(b - a for a, b in zip(changes, changes[1:])), names


@pytest.mark.parametrize(("lively", "state", "most"), [("calm", None, 5.0), ("still", None, 4.5), ("still", "sleep", 2.6), ("calm", "sleep", 2.6)])
def test_at_rest_it_draws_less_and_nothing_is_still_for_a_second(lively, state, most):
    for seed in (1, 2):
        rate, gap, _ = _run(lively, state, seed)
        assert rate <= most, (seed, rate)
        assert gap < 1.0, (seed, gap)


def test_no_quick_wag_at_the_slow_pace():
    """A wag turns over in 0.66 s: at two or three pictures a second it is a jump back and forth, so a rest has a slow pose."""
    _, _, names = _run("calm", None, 3)
    held = [name for i, (rest, name, _) in enumerate(names) if rest and i > 20]
    assert held and "wag" not in held[len(held) // 4:]


def test_a_pointer_near_brings_the_quick_pace_back():
    _, _, names = _run("calm", None, 1, seconds=6.0, pointer=lambda e: (int(e.x + e.size[0] / 2), int(e.y + e.size[1] / 2)))
    assert not any(rest for rest, _, _ in names)
    assert max(wake for _, _, wake in names if wake is not None) <= ec.FLOW_TICK_MS


def test_usual_keeps_its_pace():
    _, _, names = _run("usual", None, 1, seconds=30.0)
    assert not any(rest for rest, _, _ in names)
