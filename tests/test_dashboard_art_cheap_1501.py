"""INBOX 1501 (audit PF9): the Dashboard's constellation is cheap.

Measured at 4x CPU with 150 notes: the art was about 60 percent of the script
a Dashboard click ran in its first 2.5 s (a redraw of 7.7 ms median, thirty a
second, forever), most of it a colour string and a stroke or two fills for each
of a few hundred lines and a hundred stars. Now the lines and the stars fall
into colour buckets drawn as one `Path2D` and one fill or stroke each, and the
sketch draws only while somebody is looking: a few seconds after it mounts, is
regenerated or has the pointer on it, then it rests. The numbers are in
CHANGELOG.md; this holds the shape.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

#: Moved from dashboard.js (INBOX 1530 d), read at the margin: one IIFE, indented two spaces.
SOURCE = re.sub(r"(?m)^  ", "", (Path(__file__).resolve().parents[1] / "frontend" / "js" / "dash-art.js").read_text(encoding="utf-8"))
#: What paints: moved to dash-art-sky.js with the 2026-12-22 redesign.
SKY = re.sub(r"(?m)^  ", "", (Path(__file__).resolve().parents[1] / "frontend" / "js" / "dash-art-sky.js").read_text(encoding="utf-8"))
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _top(kind: str, name: str) -> str:
    match = re.search(rf"^{kind} {name}\b.*?^(?:\}}|\);|;)\s*$", SKY, re.S | re.M)
    assert match, f"{name} is gone from dash-art-sky.js"
    return match.group(0)


def _node(body: str):
    parts = [
        "const ART_CSS = new Map();",
        re.search(r"^const artCss = .*?^};", SKY, re.S | re.M).group(0),
        re.search(r"^const ART_LINE_STEP = .*$", SKY, re.M).group(0),
        re.search(r"^const ART_TWINKLE_STEPS = .*$", SKY, re.M).group(0),
        re.search(r"^const artBucket = .*?^};", SKY, re.S | re.M).group(0),
        "const artCoreLight = () => 50; const artGlow = () => ({});",
        _top("function", "artLine"),
        _top("function", "artDrawLines"),
        _top("function", "artDrawStars"),
        """
class Path2D { constructor() { this.n = 0; } moveTo() {} lineTo() { this.n += 1; } arc() { this.n += 1; } quadraticCurveTo() { this.n += 1; } }
const calls = { stroke: 0, fill: 0, glows: 0, segments: 0, styles: new Set() };
const ctx = {
  set strokeStyle(v) { calls.styles.add(v); }, set fillStyle(v) { calls.styles.add(v); },
  set lineWidth(v) {}, set globalAlpha(v) {}, drawImage() { calls.glows += 1; }, setLineDash() {},
  stroke(p) { calls.stroke += 1; calls.segments += p.n; }, fill(p) { calls.fill += 1; calls.segments += p.n; },
};
""",
        body,
    ]
    out = subprocess.run(["node", "-e", "\n".join(parts)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@needs_node
def test_every_joined_star_is_a_line_but_the_strokes_are_one_per_colour_step():
    """A line per star joined (its links, not every near pair as it was), still in one path a colour."""
    out = _node(
        """
const dots = [];
for (let i = 0; i < 80; i++) dots.push({ x: i, y: i, vis: 1, lit: 1, hue: i % 2 ? 120 : 200, links: i > 1 ? [dots[i - 2]] : [] });
artDrawLines(ctx, dots, 1, { dark: false, zoom: 1 });
process.stdout.write(JSON.stringify({ stroke: calls.stroke, segments: calls.segments }));
"""
    )
    assert out["segments"] == 78, "no line is lost to the bucketing"
    assert out["stroke"] == 2, "one stroke per hue and alpha step, not per line"


@needs_node
def test_a_hidden_line_layer_draws_nothing_and_stars_are_one_fill_per_colour_step():
    out = _node(
        """
const a = { x: 0, y: 0, vis: 1, lit: 1, hue: 10 };
artDrawLines(ctx, [a, { x: 5, y: 5, vis: 1, lit: 1, hue: 10, links: [a] }], 0, { dark: true, zoom: 1 });
const none = calls.stroke;
const dots = [];
for (let i = 0; i < 100; i++) dots.push({ x: i, y: i, vis: 1, lit: 1, hue: (i % 4) * 90, phase: i * 0.1, drawSize: 3 });
artDrawStars(ctx, dots, 1.5, true);
process.stdout.write(JSON.stringify({ none, fills: calls.fill, arcs: calls.segments, glows: calls.glows }));
"""
    )
    assert out["none"] == 0, "lines at zero strength (mid-glide) draw nothing"
    assert out["arcs"] == 100 and out["glows"] == 100, "a core and a glow for each of the 100 stars"
    assert out["fills"] <= 4 * (12 + 1), "one fill per hue and twinkle step, not 100"


def test_the_scene_draws_through_the_batches_and_no_colour_is_built_per_shape():
    scene = SOURCE[SOURCE.index("const scene = (t, settled = false, onto = ") : SOURCE.index("p.regenerate = ")]
    assert "artDrawLines(ctx, particles, lines, {" in scene
    assert "artDrawStars(ctx, leaving.concat(particles), t, dark)" in scene
    assert "createRadialGradient" not in scene and "ctx.arc(" not in scene and "ctx.stroke()" not in scene, "a shape drawn on its own is the cost this removed"


def test_the_sketch_draws_only_while_attended_and_wakes_on_the_card():
    sketch = SOURCE[SOURCE.index("const sketch = (p) =>") : SOURCE.index("artInstance = artStill(sketch, holder)")]
    assert "let attendUntil = performance.now() + ART_SETTLE_MS;" in sketch
    draw = sketch[sketch.index("p.draw = () => {") :]
    # L-general-1764 moved the clock check into `artShouldRest` (complexity ratchet); same rule.
    rule = SOURCE[SOURCE.index("function artShouldRest(") :][:300]
    assert "performance.now() > attendUntil" in rule
    assert "artShouldRest(" in draw[:400] and "attendUntil, holder)" in draw[:400] and "rest();" in draw[:400]
    assert "!glide && !fade && !camera.moving && !view?.tick()" in draw[:400], "a glide, a fade, a closer look or a growing sky in hand keeps the loop"
    # The listeners moved to `artAttention` (function size ratchet, 2026-12-22), which answers with what takes them off.
    heard = SOURCE[SOURCE.index("function artAttention(") :][:500]
    assert "const unattend = artAttention(holder, attend);" in sketch
    for event in ("pointerenter", "pointermove", "focusin", "touchstart"):
        assert f'"{event}"' in heard
    regen = sketch[sketch.index("p.regenerate = () => {") :]
    assert "attend();" in regen[:120], "Regenerate wakes a resting sketch"
    # The listeners go with the sketch: a theme change mounts a new one on the same holder.
    assert "holder.removeEventListener(type, attend)" in heard and "unattend();" in sketch[sketch.index("p.remove = ") :]
    assert 6000 <= int(re.search(r"^const ART_ATTEND_MS = (\d+);", SOURCE, re.M).group(1)) <= 12000
    assert int(re.search(r"^const ART_SETTLE_MS = (\d+);", SOURCE, re.M).group(1)) <= 2500, "a visit to the tab mounts a sketch; its glimpse stays short"


def test_the_soft_clouds_are_painted_small_and_the_long_list_waits_for_the_sky():
    """Opening the larger view was the page's longest task, 719 ms at 4x with 2,000 notes: gradients at full size, and
    1,000 buttons for a screen reader laid out before the first star. 421 ms with the one small and the other after."""
    js = Path(__file__).resolve().parent.parent / "frontend" / "js"
    sky = (js / "dash-art-sky.js").read_text(encoding="utf-8")
    assert float(re.search(r"const CLOUD_SCALE = ([0-9.]+);", sky).group(1)) <= 0.5
    more = (js / "dash-art-view.js").read_text(encoding="utf-8").split("async function artMore(state) {")[1].split("\n  }\n")[0]
    assert more.index("artMount(state);") < more.index("afterFrames(") < more.index("artList(")
