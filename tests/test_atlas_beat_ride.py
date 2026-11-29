"""Atlas idle (#224): the calm tail's beat rides the morph's 100 ms tick, so the two loops share one main frame.

Out of phase they asked for about 20 main frames a second at idle, and each one restyles every ring and orbit loop
(composited animations still restyle once per main frame in Chrome). Numbers are in the CHANGELOG line."""

from __future__ import annotations

from pathlib import Path

from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parent.parent
LIFE = unwrapped((ROOT / "frontend" / "js" / "atlas-life.js").read_text(encoding="utf-8"))


def _between(start: str, end: str) -> str:
    i = LIFE.index(start)
    return LIFE[i : LIFE.index(end, i)]


def test_the_calm_tail_hands_its_beat_to_a_live_morph_tick():
    frame = _between("function atlasTailFrame(tail, now)", "const ATLAS_TAIL_CALM_MS")
    assert "box.atlasRide =" in frame and "box.atlasMorphAt" in frame
    # The fallback stays a timer, so a morph that stops can never stall the tail.
    assert "clearTimeout(id)" in frame


def test_the_morph_step_runs_the_tail_first_in_its_own_task():
    step = _between("atlasRigLower.morph.run = ", "atlasTailCalm.rest.wake.delete(m.wake)")
    draw = step[step.index("m.targets ||= M.build(low)") :]
    assert "box.atlasMorphAt = now" in draw
    assert draw.index("ride?.()") < draw.index("M.pass(")
