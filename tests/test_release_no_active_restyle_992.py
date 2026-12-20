"""Source text: a forced restyle needs a rig and a browser, which the trace probe measured; this pins the wiring. Letting go of the companion no longer flips `:active` on the face (L-chat-992 b).

The face is a button over the whole 700-element rig. `:active { cursor: grabbing }` flipped at the start of the
pointerup, and `cursor` is inherited: the first read in `release` (the world, the ledges, the obstacles) paid for a
restyle of 708 elements, 56 to 91 ms at 4x CPU (a CDP trace at 1293x765, scale 2). The grabbing cursor is now set on
the face at the press and cleared after `release`'s reads, so the browser's flip finds nothing to restyle.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")
BUILD = (ROOT / "frontend" / "js" / "avatars-build.js").read_text(encoding="utf-8")


def test_the_face_has_no_active_rule_that_changes_an_inherited_property() -> None:
    assert ".nm-buddy-face:active" not in CSS


def test_the_grabbing_cursor_is_set_at_the_press_and_cleared_after_the_release_reads() -> None:
    down = BUILD[BUILD.index('face.addEventListener("pointerdown"') :]
    down = down[: down.index('face.addEventListener("pointermove"')]
    assert 'face.style.cursor = "grabbing";' in down
    release = BUILD[BUILD.index("const release = (event) => {") :]
    release = release[: release.index('face.addEventListener("pointerup", release);')]
    assert 'queueMicrotask(() => { face.style.cursor = ""; });' in release or "queueMicrotask(() => {\n        face.style.cursor" in release
