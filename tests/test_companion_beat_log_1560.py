"""Source text: the beat's guards run in a browser's timers; the perch itself is swept by perchall.js.

L-general-1560: a beat that is skipped keeps which guard answered, and a skip that leaves the perch lost asks again.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLACE = (ROOT / "frontend/js/avatars-place.js").read_text(encoding="utf-8")
SWEEP = (ROOT / "scratchpad/ui-sweeps/perchall.js").read_text(encoding="utf-8")


def _beat() -> str:
    return PLACE.split("function nameMarkBuddyBeat() {", 1)[1].split("Object.assign(K,", 1)[0]


def test_every_silent_guard_is_logged():
    beat = _beat()
    for why in ('"pinned"', '"away"', '"visit"', '"hidden"', '"busy"', '"out of sight"'):
        assert why in beat, why
    assert "nmb.beatLog" in beat


def test_a_skip_with_a_lost_perch_asks_again():
    beat = _beat()
    assert "nmb.glue?.lost" in beat and "setTimeout(nameMarkBuddyBeat, 3000)" in beat


def test_the_sweep_prints_the_log_on_a_failure():
    assert "nmb.beatLog" in SWEEP
