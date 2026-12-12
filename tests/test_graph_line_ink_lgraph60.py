"""Source text: a line's colour and floor are pure arithmetic over the theme's ink and ground, run under node; the screenshot scan is the audit's.

L-graph-60: links fell under 3:1 against the ground for every colour rule but ink's (WCAG 1.4.11); under Colour
by Age a pale blue line peaked at 1.36:1 in light. Every line colour, a tint or a token, now gets its own alpha
floor, and one that cannot reach 3:1 at full strength is mixed toward the ink until it can. Checked for each
rule's palette (Age, File, the category scheme's palest and darkest) in both themes' measured ink and ground.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

FRAME = Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph-canvas-frame.js"
PALETTE = ["#2f80ed", "#56a3f5", "#8ec2f7", "#c3dcf7", "#9aa1ad", "#17bebb", "#ffffb3", "#d9d9d9", "#ccebc5", "#ffed6f", "#4e79a7", "#e15759", "#1c1c1a", "#eceBe8"]
THEMES = {"light": ("#1c1c1a", [247, 246, 244]), "dark": ("#ecebe8", [36, 36, 34])}


def _fn(text: str, name: str) -> str:
    start = text.index(f"  function {name}(")
    return text[start : text.index("\n  }\n", start) + 5]


def test_every_rules_line_holds_three_to_one_in_both_themes() -> None:
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        pytest.skip("node is not installed")
    text = FRAME.read_text(encoding="utf-8")
    assert "function gcLineInk(" in text, "graph-canvas-frame.js has no per-colour line floor"
    consts = "".join(re.search(rf"\n  const {n} = [^\n]+\n", text).group(0) for n in ("GC_LINE_CONTRAST", "GC_LINE_COVER"))
    script = (
        consts
        + _fn(text, "gcInkAlpha")
        + _fn(text, "gcLineInk")
        + f"""
const hex = (c) => {{ const m = /^#([0-9a-f]{{6}})$/i.exec(c); if (!m) return null; const n = parseInt(m[1], 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }};
const rgbOf = (c) => hex(c) || c.match(/\\d+/g).map(Number);
const lum = (c) => c.map((v) => {{ v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }}).reduce((t, v, i) => t + v * [0.2126, 0.7152, 0.0722][i], 0);
const cr = (a, b) => {{ const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); }};
const out = [];
let GC;
const gcInkFloor = () => 0;
for (const [theme, [ink, ground]] of Object.entries({json.dumps(THEMES)})) {{
  GC = {{ s: {{ gcTokens: {{ ink, ground }} }}, gcHexToRgb: hex }};
  for (const colour of {json.dumps(PALETTE)}) {{
    const line = gcLineInk({{}}, colour.toLowerCase());
    const c = rgbOf(line.colour);
    // the weakest line the pass draws: the floor, a quiet bridge's alpha under it lifted to it
    const seen = ground.map((g, i) => g + (c[i] - g) * line.floor * GC_LINE_COVER);
    out.push({{ theme, colour, ratio: +cr(seen, ground).toFixed(2), floor: +line.floor.toFixed(3), mixed: line.colour !== colour.toLowerCase() }});
  }}
}}
console.log(JSON.stringify(out));
"""
    )
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    rows = json.loads(run.stdout)
    assert len(rows) == 2 * len(PALETTE)
    for row in rows:
        assert row["ratio"] >= 3 and 0 < row["floor"] <= 1, row
    # a colour that already reaches it keeps its own hue; the palest are mixed
    assert not next(r for r in rows if r["theme"] == "dark" and r["colour"] == "#ffffb3")["mixed"]
    assert next(r for r in rows if r["theme"] == "light" and r["colour"] == "#c3dcf7")["mixed"]


def test_the_line_pass_strokes_through_the_floor() -> None:
    text = FRAME.read_text(encoding="utf-8")
    stroke = text.split("const strokeBucket")[1].split("};")[0]
    assert "gcLineInk(s, bucket.tint ||" in stroke and "ctx.strokeStyle = line.colour" in stroke
    assert "line.floor * (bucket.level / 10)" in stroke
