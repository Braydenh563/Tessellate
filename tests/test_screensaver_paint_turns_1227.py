"""L-general-6801: a scene's heavy pictures are painted a part to a turn, and each part inside its turn.

The sky's cloud banks were one 2 s task at 4x: every gradient only recorded, then painted at the hand-over to the
card. Measured at 1440, longest task while the sky comes up: 852 to 1259 ms before, 231 to 315 after, same pixels.
"""

import json
import re
import subprocess
from pathlib import Path

from tests._app_js import frontend_text
from tests._skeleton_dom import needs_node

ROOT = Path(__file__).resolve().parents[1]


def _node(script):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


@needs_node
def test_a_bank_of_cloud_and_a_wooded_ridge_are_painted_a_part_at_a_time():
    sky = frontend_text("js/screensaver-sky.js")
    night = frontend_text("js/screensaver-night.js")
    clouds = sky[sky.index("function* clouds(") : sky.index("//: The boat as")]
    ridge = night[night.index("const ridge = (trees)") : night.index("const hill = (")]
    out = _node(
        """
let drawn = 0;
const any = new Proxy(function () {}, { get: (t, k) => (k === Symbol.toPrimitive ? () => 0 : any), apply: () => any });
const P = new Proxy({ TAU: 6.283, glow: () => drawn++, pine: () => drawn++, broadleaf: () => drawn++, wave: () => () => 0.5, inner: () => 1 },
  { get: (t, k) => t[k] ?? (() => {}) });
const mix = () => [0, 0, 0], css = () => "";
const roll = () => 0.5;
roll.of = (a, b) => (a + b) / 2;
"""
        + clouds
        + ridge
        + """
const ctx = { createLinearGradient: () => ({ addColorStop() {} }), fillRect() {} };
const most = (steps) => {
  let top = 0, before = drawn, done = false;
  while (!done) { done = steps.next().done; top = Math.max(top, drawn - before); before = drawn; }
  return top;
};
const sky = most(clouds(ctx, roll, 2400, 340, [1, 1, 1], [0, 0, 0]));
const all = drawn;
const ridged = most(ridge("pines")(ctx, roll, 2400, 270));
process.stdout.write(JSON.stringify([sky, all, ridged]));
"""
    )
    cloud_step, cloud_all, ridge_step = out
    assert cloud_all > 2000 and cloud_step <= 250
    assert ridge_step <= 10
    #: A part is painted before the next because each is a task of its own (tests/test_scene_pieces_10500.py), not read back:
    #: together the two gave 156 ms at 4x on the sky, the tasks alone 119.



@needs_node
def test_the_homes_walls_and_gardens_are_painted_a_part_at_a_time():
    #: L-general-10150: a room's wall was one 440 to 510 ms task at 4x, and is seven or eight parts of 112 ms at the most.
    rooms = frontend_text("js/screensaver-rooms.js")
    wall = rooms[rooms.index("function* wall(") : rooms.index("function windowFrame(")]
    garden = rooms[rooms.index("const garden = (kind) =>") : rooms.index("screensaverPaint.rooms = {")]
    out = _node(
        """
let drawn = 0;
const P = new Proxy({ wave: () => () => 0.5, inner: () => 1 }, { get: (t, k) => t[k] ?? (() => { drawn += 1; }) });
const FLOOR = 780, PAPERS = [[1, 1, 1]], css = () => "", tone = (c) => c;
const roll = () => 0.5; roll.of = (a, b) => (a + b) / 2; roll.pick = (list) => list[0];
const PRINTS = { sprig: () => { drawn += 1; }, plain: () => { drawn += 1; } };
const FITTED = { living: () => { drawn += 1; } }, ROOMS = { living: { glass: [[0, 0, 1, 1]] } };
const windowFrame = () => { drawn += 1; };
"""
        + wall
        + garden
        + """
const ctx = { fillRect() {} };
const go = (steps) => {
  let [parts, most, before] = [1, 0, drawn];
  while (!steps.next().done) { parts += 1; most = Math.max(most, drawn - before); before = drawn; }
  return [parts, most];
};
process.stdout.write(JSON.stringify([go(wall(ctx, roll, 2000, "living")), go(garden(0)(ctx, roll, 1520, 480))]));
"""
    )
    (wall_parts, wall_most), (garden_parts, _) = out
    assert wall_parts >= 8 and wall_most <= 40
    assert garden_parts >= 4
    #: Each part is painted before the next: a task of its own, as on the sky (test_scene_pieces_10500.py).


def test_every_drawing_helper_a_scene_calls_is_there():
    """Source text: a scene calls most helpers only on some rolls of the dice, so running one proves little.
    Two branches met here (2026-12-27): one took a helper out, the other's new scene still called it, the merge said
    nothing, and the scene died in its first frame."""
    given = frontend_text("js/screensaver-paint.js").split("window.screensaverPaint = {", 1)[1].split("}", 1)[0]
    files = sorted((ROOT / "frontend" / "js").glob("screensaver*.js"))
    text = {path.name: path.read_text(encoding="utf-8") for path in files}
    have = set(re.findall(r"\w+", given)) | {
        name for code in text.values() for name in re.findall(r"(?:screensaverPaint|\bP)\.(\w+)\s*=[^=]", code)
    }
    missing = {
        (name, helper)
        for name, code in text.items()
        if re.search(r"\bP = (?:window\.)?screensaverPaint\b", code)
        for helper in re.findall(r"\bP\.(\w+)", code)
        if helper not in have
    }
    assert not missing
