"""INBOX 686: the Dashboard's Notebook constellation glides on Regenerate.

The owner: "can you add a smooth animation for regenerating the notebook
constelation??" Regenerate used to tear the p5 sketch down and mount a new
one, so the sky changed in a single frame. Now the live sketch retargets:
stars ease to the new arrangement, unpaired ones fade in or out, the lines
fade out and back, and with interface animations off or reduced motion it is
a quick cross-fade instead. The pure parts run under node here; the frames
themselves are measured by `scratchpad/ui-sweeps/constellation686.js`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

DASH = Path(__file__).resolve().parents[1] / "frontend" / "js" / "dash-art.js"  # moved from dashboard.js, INBOX 1530 d
#: Read at the margin: the file is one IIFE, its body indented two spaces.
SOURCE = re.sub(r"(?m)^  ", "", DASH.read_text(encoding="utf-8"))

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(name: str) -> str:
    match = re.search(rf"^function {name}\(.*?^\}}", SOURCE, re.S | re.M)
    assert match, f"{name} is gone from dash-art.js"
    return match.group(0)


def _const(name: str) -> int:
    match = re.search(rf"^const {name} = (\d+);", SOURCE, re.M)
    assert match, f"{name} is gone from dash-art.js"
    return int(match.group(1))


def _node(body: str):
    script = "\n".join(_fn(n) for n in ("artEaseOut", "artEaseSoft", "artLineFade", "artRetarget")) + "\n" + body
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_the_glide_lasts_600_to_900_ms_and_the_fade_is_quick():
    assert 600 <= _const("ART_GLIDE_MS") <= 900
    assert _const("ART_FADE_MS") <= 250


@needs_node
def test_no_frame_moves_a_star_more_than_an_eighth_of_its_journey():
    """At the glide's own frame rate, the largest step of the ease is under
    1/8 of the whole: the owner's bound, before a browser adds any jitter."""
    ms, fps = _const("ART_GLIDE_MS"), _const("ART_GLIDE_FPS")
    steps = _node(
        f"const n = Math.ceil({ms} / (1000 / {fps})); const out = [];"
        "for (let i = 0; i < n; i++) out.push(artEaseOut((i + 1) / n) - artEaseOut(i / n));"
        "process.stdout.write(JSON.stringify(out));"
    )
    assert max(steps) <= 1 / 8, max(steps)
    assert all(s >= 0 for s in steps), "the ease runs backwards somewhere"
    assert abs(sum(steps) - 1) < 1e-9


@needs_node
def test_a_late_frame_stalls_the_glide_rather_than_jumping_it():
    """The glide's clock advances at most ART_GLIDE_STEP_MS a frame, so even
    the ease's fastest frame, its first, stays under the bound however late
    the browser draws it."""
    ms, cap = _const("ART_GLIDE_MS"), _const("ART_GLIDE_STEP_MS")
    first = _node(f"process.stdout.write(JSON.stringify(artEaseOut({cap} / {ms})));")
    assert first <= 1 / 8, first
    assert "Math.min(now - glide.last, ART_GLIDE_STEP_MS)" in SOURCE
    assert "glide.last = now" in SOURCE and "last: null" in SOURCE, "the clock starts at the first drawn frame"


def test_the_glide_raises_the_frame_rate_and_drops_it_back():
    assert "p.frameRate(ART_GLIDE_FPS)" in SOURCE
    assert SOURCE.count("p.frameRate(ART_FRAME_RATE)") >= 2, "the sketch never returns to its resting rate"


@needs_node
def test_the_lines_fade_out_and_back_continuously():
    out = _node(
        "const us = [0, 0.15, 0.3, 0.4, 0.5, 0.75, 1];"
        "process.stdout.write(JSON.stringify([us.map((u) => artLineFade(1, u)), us.map((u) => artLineFade(0.4, u))]));"
    )
    full, half = out
    assert full[0] == 1 and full[2] == 0 and full[3] == 0 and full[-1] == 1
    assert 0 < full[1] < 1 and 0 < full[5] < 1
    # An interrupted glide starts its lines from where they were, not from 1.
    assert half[0] == pytest.approx(0.4)


@needs_node
def test_stars_pair_by_category_and_index():
    out = _node(
        """
const shown = [
  { cat: "Work", idx: 0, x: 10, y: 20, vis: 1, drawSize: 3 },
  { cat: "Work", idx: 1, x: 30, y: 40, vis: 0.5, drawSize: 2 },
  { cat: "Home", idx: 0, x: 50, y: 60, vis: 1, drawSize: 4 },
];
const next = [
  { cat: "Work", idx: 0, size: 5 },
  { cat: "Work", idx: 1, size: 5 },
  { cat: "Work", idx: 2, size: 5 },
];
const leaving = artRetarget(shown, [{ cat: "Old", idx: 0, x: 1, y: 2, vis: 0.6, drawSize: 1 }, { cat: "Gone", idx: 0, x: 0, y: 0, vis: 0 }], next);
process.stdout.write(JSON.stringify({ next, leaving }));
"""
    )
    first, second, fresh = out["next"]
    assert first["from"] == {"x": 10, "y": 20, "vis": 1, "size": 3}
    # A star caught mid-fade starts from its drawn strength, not from full.
    assert second["from"] == {"x": 30, "y": 40, "vis": 0.5, "size": 2}
    assert fresh["from"] == {"x": None, "y": None, "vis": 0, "size": 0}, "a new star grows in where it lands"
    cats = sorted(s["cat"] for s in out["leaving"])
    assert cats == ["Home", "Old"], "unpaired stars leave; a fully faded one is dropped"
    assert next(s for s in out["leaving"] if s["cat"] == "Old")["from"]["vis"] == pytest.approx(0.6)


def test_regenerate_retargets_the_live_sketch_rather_than_rebuilding_it():
    body = SOURCE[SOURCE.index("async function renderArtWidget(body)") :]
    body = body[: body.index("\nfunction startArt")]
    regen = body[body.index('"ph:dice-five {name:rearrange}"') :]
    regen = regen[: regen.index("Save PNG")]
    assert "artInstance.regenerate()" in regen and "remove()" not in regen
    save = body[body.index('"ph:floppy-disk Save PNG"') :]
    save = save[: save.index("];")]
    assert "saveSettled()" in save, "Save PNG must save the settled layout, never a frame mid-glide"
    assert "saveCanvas" not in save


def test_interface_animations_off_and_reduced_motion_cross_fade():
    sketch = SOURCE[SOURCE.index("p.regenerate = ") :]
    sketch = sketch[: sketch.index("\n    };") ]
    # Asked when pressed, not when built, through the one list of switches (it named two of them itself; review 2026-12-22).
    assert "if (artHoldsStill()) {" in sketch
    still = SOURCE[SOURCE.index("function artHoldsStill() {") :][:400]
    assert "reducedMotionWanted()" in still and "dataset.uiMotion" in still
    assert "crossFade();" in sketch and "fade = { snap:" in SOURCE, "the still path is a cross-fade of the old picture"
    assert "(now - fade.start) / ART_FADE_MS" in SOURCE


# The constellation has a light well, fades between themes and keeps its shape and height across a theme change (INBOX 803, 838).

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"


def _front_css(name: str) -> str:
    return (CSS / name).read_text(encoding="utf-8")


def test_the_constellation_has_a_light_well_and_fades_between_themes():
    js = SOURCE
    # HSL lightness 250 clamps to white, the card's own colour: no well.
    assert "250 - (y / height) * 10" not in js
    # The well went with the ground (L-ui-modernisation-6400: navy in the dark): the sky stands on the card's own surface,
    # and the clouds are its light. Nothing fills the picture behind them.
    sky = (JS / "dash-art-sky.js").read_text(encoding="utf-8")
    ground = sky[sky.index("function artGround("):].split("\n  }\n", 1)[0]
    assert "createLinearGradient" not in ground and "washHue" not in sky + js
    body = js[js.index("function refreshArtForTheme("):].split("\nfunction ", 2)[0]
    assert 'className = "art-veil"' in body
    # No veil, so an instant change, with reduced motion or animations off.
    assert "reducedMotionWanted()" in body and 'uiMotion === "off"' in body
    css = _front_css("dash-art-lazy.css")
    veil = css[css.index(".art-holder > .art-veil {"):].split("}", 1)[0]
    #: The motion scale made the fade the slow token itself (it was one and a half times it): still a token, so off means instant.
    assert "transition: opacity var(--ui-slow)" in veil or "transition: opacity calc(var(--ui-slow)" in veil


# A theme change keeps the constellation's shape and height (INBOX 838).


def test_the_constellation_keeps_its_shape_and_its_height_across_a_theme_change():
    """"swapping between light and dark mode collapses the notebook
    constellation and joltingly redraws it without it staying the same shape"
    (INBOX 838). Measured over a theme switch: the holder fell 220px to 0 for a
    frame (the veil is absolute, so the canvas alone gave it height), and every
    star's drift restarted from phase 0 (up to 6px)."""
    css = (CSS / "dash-art-lazy.css").read_text(encoding="utf-8")
    holder = css[css.index(".art-holder {") :].split("}", 1)[0]
    assert "min-block-size: 280px;" in holder and "const ART_HEIGHT = 280;" in SOURCE
    js = SOURCE
    # The drift is read off a page-lifetime clock, never a sketch's own (moved
    # on only by an idle rest, so the stars go on from where they stopped).
    assert re.search(r"const artClock = \{\s*epoch: performance\.now\(\),", js)
    assert "p.millis() * 0.0003" not in js
    # One place reads it, `drift`, which every draw goes through (the frame, Save PNG, the repaint after a
    # resize or under a pointer), so none of them can move the stars by reading it differently.
    assert js.count("artDriftMs(clock)") == 1 and "scene(drift())" in js and "scene(drift(), true, " in js


@needs_node
def test_a_second_regenerate_leaves_at_rest_not_at_the_peak_speed() -> None:
    """L146. An interrupted glide restarted at the ease-out's peak: a star's fastest step was 13 to 16 px against 7 before. The interrupting glide eases in and out: its fastest frame is half the ease-out's."""
    ms, fps = _const("ART_GLIDE_MS"), _const("ART_GLIDE_FPS")
    out = _node(
        f"const n = Math.ceil({ms} / (1000 / {fps})); const peak = (f) => Math.max(...Array.from({{ length: n }}, (_, i) => f((i + 1) / n) - f(i / n)));"
        "process.stdout.write(JSON.stringify({ out: peak(artEaseOut), soft: peak(artEaseSoft), start: artEaseSoft(0.01) / artEaseOut(0.01), end: artEaseSoft(1) }));"
    )
    assert out["soft"] <= 0.55 * out["out"], out
    assert out["soft"] <= 1 / 16 and out["end"] == 1
    assert out["start"] < 0.1, "it leaves at rest"
    assert "soft: u < 1 && !!glide" in SOURCE and "glide?.soft ? artEaseSoft(u) : artEaseOut(u)" in SOURCE


def test_a_setting_the_picture_is_not_painted_from_leaves_it_alone():
    """Source text: measured in a browser at a quarter of the speed, a glass press went from 220 to 340 ms to under 40 (L-general-5703)."""
    js = SOURCE
    refresh = js[js.index("function refreshArtForTheme("):]
    assert refresh.index("if (artPaint() === artPainted) return;") < refresh.index("startArt(holder)")
    paint = next(line for line in js.splitlines() if "const artPaint = " in line)
    for part in ("resolvedTheme()", "currentAccentHex()", "faces.changes", "devicePixelRatio"):
        assert part in paint
