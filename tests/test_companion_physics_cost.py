"""What a carried or thrown companion costs per frame (owner, 2026-10-17:
"when throwing companions around the physics and movement was insanely
framey and laggy and not clean"; BACKLOG 2026-10-12: "about 4 frames a
second").

Measured, not guessed (`/tmp` sweep, Chromium, 1440x900): the loop was
already one rAF on transforms with a capped dt, and the frames were lost to
style recalculation, not script. Two things made each frame's restyle of
`#nm-buddy` expensive:

- `body:has(dialog[open]:modal, .modal-overlay:not(.hidden), ...) #nm-buddy`
  is matched against the whole document every time the companion's own style
  changes, which is every frame it moves (4.7 ms of a 16.7 ms frame; 0.2 ms
  without it). JS now sets `data-cover` on the companion when a dialog,
  modal overlay or the lock screen is up, and the CSS reads that.
- `--nmb-sway` was an inherited custom property written on `#nm-buddy` every
  frame, which restyles every descendant of the figure (53 to 140 elements,
  7 to 15 ms). The lean is now written on the figure and the legs, the only
  elements that wear it (the perf agent's 27ec556, found independently).

These are static checks because the number only shows in a browser; the
sweep that measures it is described in
`docs/roadmap/archive/agent-remaining/companion-physics-1017.md`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text
from tests._js_scope import unwrapped_whole
from tests.test_companion_landing_1683k import landing_js

ROOT = Path(__file__).resolve().parents[1]
#: The companion's code: the throw itself moved to the lazy companion-throw.js (INBOX 1301 D6).
AV = "\n".join(frontend_text(n) for n in ("avatars.js", "companion-throw.js"))
CSS_DIR = ROOT / "frontend" / "css"


def _css() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(CSS_DIR.glob("*.css")))


def _fn(name: str) -> str:
    start = AV.index(f"function {name}(")
    return AV[start : AV.index("\n}\n", start) + 2]


def test_no_document_wide_has_rule_is_matched_against_the_companion() -> None:
    bad = re.findall(r"(?:^|[\n,])\s*(?:body|html|:root):has\([^{}]*\)\s+#nm-buddy", _css())
    assert not bad, "an ancestor :has() is re-matched over the whole DOM on every restyle of #nm-buddy"


def test_a_cover_over_the_page_is_a_flag_the_script_sets() -> None:
    css = _css()
    assert re.search(r'#nm-buddy\[data-cover="lock"\]\s*\{\s*display:\s*none', css)
    assert re.search(r"#nm-buddy\[data-cover\]:not\(\.nm-viewer-figure > \*\)\s*\{[^}]*opacity:\s*0", css)
    fn = _fn("nameMarkBuddyCoverCheck")
    assert "dataset.cover" in fn and ":modal" in fn and "lock-overlay" in fn
    # The watch is the body's one shared observer (status-bar.js), no longer one of its own (L-general-523).
    assert "bodyNodesAdded.watch.push(nmb.coverWatch)" in AV


def test_sway_is_written_on_the_parts_that_wear_it_not_on_the_companion() -> None:
    # 27ec556 (the perf agent) and this branch found the same cause: an inherited
    # custom property set on #nm-buddy every frame restyles the whole drawing.
    assert "--nmb-sway" not in AV and "--nmb-sway" not in _css()
    fn = _fn("nameMarkBuddySway")
    assert ".nm-figure" in fn and ".nmb-leg" in fn and "style.rotate" in fn


def test_the_carry_writes_the_turn_only_when_it_changes() -> None:
    src = AV[AV.index("const follow = () => {") :][:1800]
    assert "dataset.turn !==" in src, "a same-value attribute write still dirties the companion's style"


def test_the_flight_frame_is_time_based_capped_and_writes_no_layout_properties() -> None:
    src = _fn("nameMarkBuddyThrow")  # the whole function: a fixed window broke when the bonk and fall lines grew it (1109)
    frame = src[src.index("const frame = (now) =>") : src.index("const next = () =>")]
    assert "Math.min(32, Math.max(0, now - then))" in frame
    # The flight's own step, wrapped by the throw's fates (INBOX 1301 D6), at a fixed 16ms:
    # stepped once at the release (`companionThrowPlan`, 2026-10-27); the frame draws the path.
    assert re.search(r"companionThrowStep\(s, 16, room, feel, nameMarkBuddyFlightStep", _fn("companionThrowPlan"))
    assert "companionThrowAtTime(path, flown)" in frame
    # Nothing in a frame reads the page: the owner's lag log (2026-10-27) had
    # the landing's obstacle search in the flight's last frame.
    for forbidden in ("getBoundingClientRect", "offsetWidth", "offsetHeight", "style.left", "style.top", "setInterval", "setTimeout",
                      "nameMarkBuddyThrowSpot", "nameMarkBuddyDrop", "nameMarkBuddyObstacles", "nameMarkBuddyLandNear", "nameMarkBuddyWorld",
                      "nameMarkBuddyLedges", "nameMarkBuddyEdges", "getComputedStyle", "companionThrowStep"):
        assert forbidden not in frame
    assert src.count("requestAnimationFrame(") == 1


needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@needs_node
def test_the_flight_lands_in_the_same_place_at_60_and_144_hz() -> None:
    consts = re.search(r"^const NMB_THROW = .*;$", AV, re.M).group(0)
    src = _fn("nameMarkBuddyFlightStep")
    script = "\n".join(
        [
            consts,
            landing_js(AV),  # INBOX 1683 k: the step lands by outcome (companion-throw.js)
            src,
            "const W = { left: 0, right: 1376, top: 48, floor: 780, ledges: [] };",
            "const k = { ...NMB_THROW, bounce: 0.4, ground: 0.006, air: 0.0011, spin: 0 };",
            # Frame at `hz`, the way the loop does: dt capped at 32, stepped in pieces of at most 16.
            "function fly(hz, vx, vy) { let s = { x: 200, y: 400, vx, vy, rot: 0, t: 0, on: null, rest: false };"
            + " const frame = 1000 / hz; let guard = 0;"
            + " while (!s.rest && guard++ < 5000) { let dt = Math.min(32, frame); while (dt > 0 && !s.rest) { s = nameMarkBuddyFlightStep(s, Math.min(16, dt), W, k); dt -= 16; } }"
            + " return { x: s.x, y: s.y, t: s.t }; }",
            "console.log(JSON.stringify([[1.2, -0.5], [2.5, -1.2], [-1.8, -0.2]].map(([vx, vy]) => [fly(60, vx, vy), fly(144, vx, vy), fly(30, vx, vy)])));",
        ]
    )
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    for a, b, c in out:
        assert abs(a["x"] - b["x"]) < 120 and abs(a["x"] - c["x"]) < 120, (a, b, c)
        assert abs(a["y"] - b["y"]) < 12 and abs(a["y"] - c["y"]) < 12, (a, b, c)


def test_the_atlas_rig_reads_style_once_before_it_writes_any() -> None:
    # A thrown Atlas ran at 29 fps at 1x CPU and 5 fps at 4x: each arm read its
    # probe and then wrote its transform, so the next arm's read (and the
    # head's) forced another restyle, on top of the flight's own writes.
    motion = unwrapped_whole(ROOT / "frontend" / "js" / "atlas-motion.js")
    # (Since INBOX 1766 the reads are the look's, a task after a drawn frame; the frame reads nothing.)
    start = motion.index("atlasRigWake.look = function atlasRigLook(")
    body = motion[start : motion.index("\n};\n", start)]
    first_write = min((i for i in (body.find("setProperty("), body.find("setAttribute("), body.find(".style.rotate =")) if i >= 0), default=-1)
    for read in ("atlasRigRead(", "getComputedStyle("):
        assert body.count(read) == 1, f"{read} is read once"
        if first_write >= 0:
            assert body.index(read) < first_write, f"{read} comes after a write"
    # Moved by audit 1031 HR1: the probe's animation state is kept by its
    # animation events (`atlasProbeWatch`), so the frame scans no list at all
    # (it was one getAnimations() per arm per frame, 25 to 190 ms in a turn);
    # the one scan left seeds the set when the rig attaches.
    assert "getAnimations()" not in body, "the frame reads the animation list from events, not a scan"
    assert "arm.probe.getAnimations()" in motion[motion.index("function atlasProbeWatch(") :][:900]


def test_the_release_reads_the_page_before_it_writes_the_companion() -> None:
    # companion-1018 (measured, scratchpad/ui-sweeps/releasetrace.js, Atlas at 4x):
    # the release task was 245 ms because each read after a write restyled the
    # whole drawing again (UpdateLayoutTree over 400 to 625 elements, 55 to 67 ms,
    # three times). The obstacle and ledge reads (a drop's `nameMarkBuddyDrop`, a
    # throw's `nameMarkBuddyWorld`) are of the page, not of the companion, so
    # they come first, in the one restyle the box read already pays for.
    build = AV[AV.index("function nameMarkBuddyBuild(") :]
    release = build[build.index("const release = (event) =>") : build.index('face.addEventListener("pointerup", release)')]
    first_write = release.index('buddy.style.translate = ""')
    # INBOX 1429: the box read is gone altogether (the pick-up box plus the pull, no layout read).
    assert "getBoundingClientRect" not in release
    assert release.index("const b = drag.box") < release.index("nameMarkBuddyDrop(") < first_write
    assert release.index("nameMarkBuddyWorld(") < first_write
    assert "nameMarkBuddyThrow(buddy, v[0], v[1], world, plan);" in release
    # The whole flight and its landing, planned before the first write (2026-10-27).
    assert release.index("companionThrowPlan(") < first_write
    assert release.count("nameMarkBuddyDrop(") == 1, "the drop's spot is worked out once, up front"
    assert "nameMarkBuddyMoveTo(buddy, landed)" in release


def test_the_landing_reads_the_page_before_the_landing_frame_writes() -> None:
    # The same for a flight's last frame: the landing's spot is worked out from
    # the step that comes to rest, before any write. Since 2026-10-27 that is at
    # the release (`companionThrowPlan`, before the release's writes), not in the
    # last frame, which the drawing had dirtied (217ms at 4x CPU, throw5.js).
    throw = _fn("nameMarkBuddyThrow")
    frame = throw[throw.index("const frame = (now) =>") : throw.index("const next = () =>")]
    # Stated intent unchanged (no measuring in a frame after its writes); the
    # spot is now asked for by `spotNow` (idle time, or before the first frame
    # of a flight too short to have any), and the frame only takes its cache.
    assert "nameMarkBuddyThrowSpot(" not in frame and "plan.land()" in throw and "const spot = spotNow();" in frame
    assert "nameMarkBuddyThrowSpot(companionThrowAt(s))" in _fn("companionThrowPlan")
    assert "nameMarkBuddyThrowLand(buddy, s, tab, spot)" in frame
    land = _fn("nameMarkBuddyThrowLand")
    assert "(buddy, s, tab, spot)" in land and "nameMarkBuddyDrop(" not in land, "the landing is handed its spot, never reads it after the writes"
    assert "nameMarkBuddyDrop(" in _fn("nameMarkBuddyThrowSpot")
