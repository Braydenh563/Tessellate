"""Source text: a forced style pass is a timing cost no unit test observes; the shape that avoids it is pinned here.

L-general-1110: the blink's timer asked `box.getAnimations()` (`atlasBlink.settling`) and `getComputedStyle` (`atlasBlinkMay`)
on a page a tab or Settings had just flipped, so the timer paid the arriving page's restyle (23ms max, 12.8 median at 4x, 9 blinks).
Like the rig's look (`atlasRigWake.look`, INBOX 1560), it waits out `uiSettlingUntil`.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOTION = (ROOT / "frontend" / "js" / "atlas-motion.js").read_text(encoding="utf-8")


def test_the_blink_tick_waits_out_a_page_that_is_arriving_before_it_reads_anything():
    tick = MOTION[MOTION.index("function atlasBlinkTick()") :]
    tick = tick[: tick.index("\n  }\n")]
    guard = tick.index("uiSettlingUntil")
    assert guard < tick.index("atlasBlinkMay(box)")
    assert guard < tick.index('document.querySelectorAll(".atl-figure-box")')
    assert "setTimeout(atlasBlinkTick, arriving + 16)" in tick[guard : tick.index('document.querySelectorAll(".atl-figure-box")')]


def test_a_blink_that_waited_for_the_face_to_settle_waits_for_the_page_too():
    blink = MOTION[MOTION.index("function atlasBlink(box") :]
    blink = blink[: blink.index("\n  }\n")]
    assert "uiSettlingUntil" in blink
    assert blink.index("uiSettlingUntil") < blink.index("atlasBlink.settling(box)")
