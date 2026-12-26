"""L-ui-modernisation-368: the desktop companion's idle reads flowy, not framey.

The idle cycle is 24 shipped pictures at 6 a second (`engine.IDLE_FPS`): each step was a cut, 6 pictures a second.
The runner now tweens each step: the half-way dissolve of the two pictures, then the new one half a step later, so
12 pictures a second (the rest redraw cap) and each change half as large. The cost is won back: the straight
pictures the pose warp reads are kept for the whole cycle (it held 8 of 24, so every idle draw resized one).
Fixed clock, fake Win32."""

from __future__ import annotations

import numpy as np

from tessellate.core.overlay import tween
from tessellate.core.overlay import sprites
from tests._wait import wait_for
from tests.test_overlay_runner import make


def _alpha_delta(a: bytes, b: bytes) -> int:
    return int(np.abs(np.frombuffer(a, np.uint8).astype(int) - np.frombuffer(b, np.uint8).astype(int)).sum())


def _idle_out(r, clock):
    out = r.engine.update(clock.t)
    return out._replace(frame="idle3", pose=None, fx=None, clip=None, flip=False, alpha=1.0, wake_ms=None, flow=None, tail=None, face=None, prop=None)


def test_an_idle_step_shows_the_half_way_picture_then_the_new_one_half_a_step_later() -> None:
    r, fake, clock, *_ = make(reduced=False)
    assert r.start()
    r.show()
    assert wait_for(lambda: r.host.visible)
    idle = _idle_out(r, clock)
    r._apply(idle)  # from the start's idle0 this step is itself a tween: its half-way picture is queued to the overlay thread
    assert fake.drained()  # drawn before the count is read (a read before it saw it arrive as this step's picture)
    before = len(fake.layered)
    wake = r._apply(idle._replace(frame="idle4"))
    half = 0.5 / r.engine._idle_fps()
    assert wake is not None and 0.8 * half * 1000 <= wake <= 1.1 * half * 1000, wake  # one wake for the in-between, not 16 ms polls
    assert fake.drained() and len(fake.layered) == before + 1
    a, b = r.sprites.frame("idle3", r._fdpi()), r.sprites.frame("idle4", r._fdpi())
    mid = sprites.mix(a, b, 0.5)
    assert mid is not None and fake.layered[-1]["size"] == (mid.width, mid.height)
    assert fake.layered[-1]["pixels"][: len(mid.bgra)] == mid.bgra  # the half-way picture itself
    clock.t += wake / 1000.0
    streams = r.engine.update(clock.t).flow or (1,) * 12
    after = r._apply(idle._replace(frame="idle4", flow=streams))
    assert r._last_key[8] is None  # the in-between wake built nothing: the newer streams wait for the next step
    assert fake.drained() and len(fake.layered) == before + 2
    assert r._blend is None and (after is None or after > 100)  # the step ends on the new picture and goes back to the engine's wake
    whole, step = _alpha_delta(a.bgra, b.bgra), _alpha_delta(a.bgra, mid.bgra)
    print(f"idle step change: cut {whole}, tweened {step} and {_alpha_delta(mid.bgra, b.bgra)}")
    assert step <= 0.6 * whole
    r.stop()


def test_reduced_motion_cuts_the_idle_step() -> None:
    r, fake, clock, *_ = make(reduced=True, reduced_reason="setting")
    assert r.start()
    r.show()
    assert wait_for(lambda: r.host.visible)
    idle = _idle_out(r, clock)
    r._apply(idle)
    assert fake.drained()
    before = len(fake.layered)
    wake = r._apply(idle._replace(frame="idle4"))
    assert fake.drained()
    assert len(fake.layered) - before <= 2 and r._blend is None and (wake is None or wake > 100)  # a cut: no in-between, no fast wake
    assert fake.layered[-1]["pixels"][: len(r._target.bgra)] == r._target.bgra
    r.stop()


def test_the_straight_pictures_for_the_whole_cycle_are_kept() -> None:
    spr = sprites.SpriteSet("masculine")
    first = [spr._pose_image(f"idle{i}", 96, False) for i in range(sprites.IDLE_COUNT)]
    stands = [spr._pose_image(n, 96, False) for n in ("stand", "look", "sit")]
    again = [spr._pose_image(f"idle{i}", 96, False) for i in range(sprites.IDLE_COUNT)]
    assert all(x is y for x, y in zip(first, again))  # was 0 of 24: the cache held 8, so every idle draw resized
    assert stands[0] is spr._pose_image("stand", 96, False)


def test_the_tween_is_one_in_between_a_step() -> None:
    assert tween.STEPS == 1  # 12 pictures a second at 6 idle steps: the rest redraw cap
