"""Source text: the rest beat cost was measured in a running page, so the test pins the JS that stops the beat at rest and wakes it on input.

L184: at rest the tail's beat stops, and input or a change of what the figure does wakes it.

Measured 2026-11-14 (L184 progress): with Motion at rest set to still, the tail's functions cost 17.6 ms a
minute, all of it the 400 ms rest beat (`ATLAS_TAIL_REST_BEAT_MS`) that rewrote the chest's swell and read
the rest gates. 2026-11-21 before this change (`tailcost.js`, 30 s, feminine, still): atlas-life.js 42.5 ms a
minute, `atlasBreathFrame.put` 24.4 of it. Now the beat ends once the figure is resting (`atlasTailCalm.resting`)
and leaves a waker: the input listeners call it, and so does the rig's observer (a class, a pose, a mood:
`atlasRigWake`, then `atlasTailWake`); the desk window's own state change calls `atlasTailCalm.rest.stir`.
The chest holds through the rest and goes on from the held phase, not a jump.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
LIFE = unwrapped((ROOT / "frontend" / "js" / "atlas-life.js").read_text(encoding="utf-8"))
DESK = (ROOT / "frontend" / "js" / "desk-companion.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    match = re.search(rf"^function {name}\(.*?^\}}", LIFE, re.S | re.M)
    assert match, f"{name} is gone from atlas-life.js"
    return match.group(0)


def test_the_resting_beat_leaves_a_waker_and_sets_no_timer() -> None:
    frame = _fn("atlasTailFrame")
    hold = frame[frame.index("if (holds) {") :]
    hold = hold[: hold.index("\n  }\n") if "\n  }\n" in hold else len(hold)]
    rest_at = hold.index("atlasTailCalm.resting(box, tail.state)")
    timer_at = hold.index("setTimeout(")
    assert rest_at < timer_at, "the resting check comes before the 400 ms re-arm"
    between = hold[rest_at:timer_at]
    assert "atlasTailCalm.rest.wake.add(" in between and "return;" in between, "a resting figure leaves a waker and returns"
    assert "atlasTailWake(box)" in between, "the waker restarts the beat through the one wake path"


def test_a_desk_state_change_stirs_the_rest() -> None:
    assert re.search(r"atlasTailCalm\.rest\.stir = \(\) =>", LIFE), "one stir that calls every waker"
    show = DESK[DESK.index("function show(next)") :]
    show = show[: show.index("\n  }\n")]
    assert "atlasTailCalm?.rest.stir" in show, "the desk window's state change wakes a stopped beat"


def test_the_chest_goes_on_from_its_held_phase_after_a_rest() -> None:
    # Intent kept, mechanism moved (merge of #230): the chest is a compositor loop on each `.atl-lw-torso`, not the
    # `atlasBreathFrame.put` writes, so the rest holds it with `pause()` (the phase stays) and plays it back, never a cancel.
    start = LIFE.index("const anims = box.atlasTorsos.map((el) => {")
    breath = LIFE[start : LIFE.index("box.atlasBreath = { look, anims", start)]
    assert "iterations: Infinity" in breath, "the breath never ends, so the rest collects it"
    sync = LIFE[LIFE.index("atlasTailCalm.rest.sync = (box, state) => {") :]
    sync = sync[: sync.index("return resting;")]
    assert "iterations === Infinity" in sync and "a.pause()" in sync, "a rest pauses the endless loops, keeping their phase"
    assert 'a.playState === "paused") a.play()' in sync, "and leaving it plays the ones it paused from there"
    assert ".cancel()" not in sync and "currentTime" not in sync, "nothing restarts or jumps the chest"
