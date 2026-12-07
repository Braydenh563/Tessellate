"""A note under a resting pointer stops drawing.

L-graph-54, the owner's lag log: gcRequestDraw 41 to 58 calls/s for 12 s on a 41-note map that
looked settled. Reproduced with arrows on and the pointer resting on a note: 29 to 59 draws/s for
20 s. The spark that laps the pointed-at note's links asked for every frame, and the 300-frame
cap never came, because `gcDrawComposed` zeroed `selfFrames` after the hover's own frame had
counted itself. After: the spark plays one lap (146 frames, 2.4 s) and then 0 draws/s; a spark
forced never to end stops after 306 frames.
"""

import json
import re
import shutil
import subprocess

import pytest
from tests._js_scope import canvas_text

CANVAS = canvas_text()


def _function(text: str, name: str) -> str:
    start = re.search(rf"\nfunction {name}\(", text).start() + 1
    return text[start : text.index("\n}\n", start) + 2]


def _node(script: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


DRIFT = "\n".join(
    [
        _function(CANVAS, "gcQuadAt"),
        _function(CANVAS, "gcDrawDrift"),
        """
let now = 1000;
const performance = { now: () => now };
const gcTokens = { muted: "#888" };
const ctx = { beginPath() {}, arc() {}, fill() {}, globalAlpha: 1, fillStyle: "" };
const drift = [{ a: { x: 0, y: 0 }, b: { x: 10, y: 0 }, bow: null, bucket: { style: { colour: "muted" } } }];
const s = { hoveredId: 7 };
const seen = [];
for (const at of [1000, 2000, 3300, 3401, 9000]) { now = at; seen.push(gcDrawDrift(ctx, s, drift, 1)); }
s.hoveredId = 8; now = 9100; seen.push(gcDrawDrift(ctx, s, drift, 1));
console.log(JSON.stringify(seen));
""",
    ]
)


def test_the_spark_plays_one_lap_per_hover():
    assert _node(DRIFT) == [True, True, True, False, False, True]


def test_the_frame_asks_again_only_while_the_spark_laps():
    assert "if (drift.length && gcDrawDrift(ctx, s, drift, k)) f.fading = true;" in CANVAS
    assert "if (!layer && !drifting) s.driftFor = null;" in CANVAS


def test_the_composer_keeps_the_count_the_hover_frame_made():
    composed = _function(CANVAS, "gcDrawComposed")
    assert "if (!s.drawQueued) s.selfFrames = 0;" in composed
    assert re.search(r"else if \(!moving\) \{\s*s\.selfFrames = 0;", composed) is None
