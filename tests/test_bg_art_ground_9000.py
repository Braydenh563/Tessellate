"""Source text: the builders run in node on a canvas that writes down its calls, as a browser gives back only pixels.

The backgrounds drawn on the ground, and the redrawn ones (L-ui-modernisation-8500): what each picture must hold."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import joined_file, shared_js

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
SETTINGS = FRONTEND / "js" / "settings.js"

_SCRIPT = r"""
const fs = require("fs"), vm = require("vm");
const luma = fs.readFileSync(process.argv[3], "utf8").match(/function bgLuma[\s\S]*?\n}\n/)[0];
const noop = () => {};
const sheet = (name, log) => {
  const g = { canvas: null };
  for (const k of ["beginPath", "closePath", "stroke", "fill", "drawImage", "save", "restore", "clip", "translate", "fillRect", "setTransform"]) g[k] = noop;
  g.arc = (x, y, r) => log.push(["arc", x, y, r]);
  g.drawImage = () => log.push(["picture", g.globalCompositeOperation]);
  g.createLinearGradient = g.createRadialGradient = () => ({ addColorStop: noop });
  g.moveTo = (x, y) => log.push([name, x, y]);
  g.lineTo = (x, y) => log.push([name, x, y, true]);
  return g;
};
const log = [];
const setting = [];
const canvas = () => ({ width: 0, height: 0, style: {}, getContext: () => sheet("setting", setting), toDataURL: () => "" });
const box = { document: { addEventListener: noop, createElement: canvas }, window: { addEventListener: noop }, onViewportResize: noop, navigator: {}, performance: { now: () => 0 }, console };
vm.createContext(box);
vm.runInContext(shared + luma + fs.readFileSync(process.argv[2], "utf8") + "\nthis.B = BG_ART_BUILDERS;", box);
const p = { width: 1440, height: 900, canvas: { style: {} }, drawingContext: sheet("one", log), clear: noop, twin: { canvas: { style: {} }, g: sheet("two", log), clear: noop } };
const run = (name, start) => {
  log.length = 0;
  p.canvas.style = {}; p.twin.canvas.style = {};
  const style = box.B[name](p, { dark: true, density: 1, baseHue: 220, still: false, start });
  style.init();
  style.settle();
  return style;
};
BODY
"""


def _node(tmp_path, body: str):
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    script = tmp_path / "run.js"
    script.write_text(f"const shared = {json.dumps(shared_js())};{_SCRIPT.replace('BODY', body)}", encoding="utf-8")
    run = subprocess.run([node, str(script), str(joined_file("bg-art.js")), str(SETTINGS)], capture_output=True, text=True, timeout=60, check=False)
    assert run.returncode == 0, run.stderr[-800:]
    return json.loads(run.stdout)


def test_a_map_is_drawn_on_the_sheet_nobody_sees(tmp_path):
    """A whole map in one frame was 8.3ms. It is drawn over six, on the hidden canvas, and only then shown."""
    out = _node(
        tmp_path,
        """
const style = run("contours", 7);
const rows = [];
for (let i = 0; i < 24; i++) {
  log.length = 0;
  const shown = p.canvas.style.opacity === "0" ? "two" : "one";
  style.frame(0);
  rows.push([log.length, log.filter((one) => one[0] === shown).length]);
}
console.log(JSON.stringify(rows));
""",
    )
    assert all(seen == 0 for _, seen in out), "a line was drawn on the sheet in view"
    drawn = [n for n, _ in out]
    assert sum(drawn) > 1000
    assert max(drawn) < sum(drawn) / 4 * 0.5, "one frame of six carries half a map"


def test_no_groove_runs_through_a_stone(tmp_path):
    """Two halves of one groove that passed a stone on two sides met in a line straight across it."""
    out = _node(
        tmp_path,
        """
const jumps = [];
for (let start = 0; start < 12; start++) {
  const style = run("sand", start * 977);
  for (let i = 0; i < 1500; i++) style.frame(0);
  for (let i = 0; i + 1 < log.length; i++) {
    const [a, b] = [log[i], log[i + 1]];
    if (!a[3] && b[3]) jumps.push(Math.abs(a[2] - b[2]));
  }
}
console.log(JSON.stringify([jumps.length, Math.max(...jumps.slice(0, 1e5)), jumps.some((v) => !(v < 60))]));
""",
    )
    assert out[0] > 10_000
    assert out[2] is False, f"a groove jumped {out[1]:.0f}px in one step"


def test_no_groove_crosses_the_rings_about_a_stone(tmp_path):
    """A second stone's push put a groove back over the first one's rings."""
    out = _node(
        tmp_path,
        """
let [near, points] = [Infinity, 0];
for (let start = 0; start < 40; start++) {
  setting.length = 0;
  const style = run("sand", start * 977);
  for (let i = 0; i < 400; i++) style.frame(0);
  const rings = {};
  for (const [kind, x, y, r] of setting) if (kind === "arc") rings[x] = [x, y, Math.max(r, rings[x]?.[2] || 0)];
  for (const [x, y, r] of Object.values(rings)) for (const one of log) {
    if (one[0] !== "one") continue;
    points++;
    near = Math.min(near, Math.hypot(one[1] - x, one[2] - y) - r);
  }
}
console.log(JSON.stringify([points, near]));
""",
    )
    assert out[0] > 100_000
    assert out[1] > 0, f"a groove is {-out[1]:.0f}px inside a ring"


def test_a_still_garden_has_its_stones(tmp_path):
    """Drawn first, the stones were raked off again: a still picture and the card in Settings had grooves about nothing."""
    out = _node(
        tmp_path,
        """
const style = box.B.sand(p, { dark: true, density: 1, baseHue: 220, still: true, start: 7 });
style.init();
style.settle();
const at = log.findIndex((one) => one[0] === "picture");
console.log(JSON.stringify([log[at], log.length - 1 - at, at]));
""",
    )
    assert out[0] == ["picture", "destination-over"]
    assert out[1] == 0 and out[2] > 1000, "the stones go under the grooves, after the last of them"


def test_the_leaves_at_the_foot_lie_apart():
    """By chance alone, nine flakes were one heap: each has a place of its own along the foot."""
    quiet = (FRONTEND / "js" / "bg-art-quiet.js").read_text(encoding="utf-8")
    assert "place(w) - size / 2" in quiet
