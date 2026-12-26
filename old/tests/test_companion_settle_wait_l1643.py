"""Source text: how many size-observer passes a look costs is a frame-timing property a unit test cannot
observe without a browser; the counts were measured in Playwright (below).

A page still arriving (`uiSettlingUntil`, 400ms after a tab press) is waited out with one timer, not
one frame and two passes of the companion's size observer a try (L-chat-1643).

Measured 2026-12-21, 1280x752, 4x CPU, 14 tab switches with a poof before each, 3 rounds: the shared
observer ran 477, 555, 577 callbacks (about 38 a switch), 250 of the 386 `nameMarkBuddyAfterCleanTask`
looks being retries inside the settling window; after, 366, 315, 294 (about 23 a switch), 118 looks.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_after_clean_waits_out_the_settling_window_before_the_observer() -> None:
    state = frontend_text("avatars-state.js")
    body = state[state.index("afterClean(fn, tries = 6") :]
    body = body[: body.index("restOrder:")]
    wait = body.index("if (settling > 0 && tries > 1) return void setTimeout(nmb.afterClean, settling, fn, tries - 1, snap, calm);")
    assert wait < body.index("(nmb.afterLayout || setTimeout)(function nameMarkBuddyAfterCleanTask()")


def test_the_rig_look_waits_for_the_settling_end_not_every_100ms() -> None:
    motion = frontend_text("atlas-motion.js")
    look = motion[motion.index("atlasRigWake.look = function atlasRigLook(") :]
    look = look[: look.index("atlasRigWake.look.soon = ")]
    assert "atlasRigWake.look.soon(rig, Math.max(100, (globalThis.uiSettlingUntil || 0) - now))" in look
    assert "atlasRigWake.look.soon(rig, 100);" not in look
