"""L-general-6801: a scene's heavy pictures are painted a part to a turn, and each part inside its turn.

The sky's cloud banks were one 2 s task at 4x: every gradient only recorded, then painted at the hand-over to the
card. Measured at 1440, longest task while the sky comes up: 852 to 1259 ms before, 231 to 315 after, same pixels.
"""

import json
import subprocess

from tests._app_js import frontend_text
from tests._skeleton_dom import needs_node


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
let painted = 0, unpainted = 0;
const raster = () => { unpainted = Math.max(unpainted, drawn - painted); painted = drawn; };
const P = new Proxy({ TAU: 6.283, raster, glow: () => drawn++, pine: () => drawn++, broadleaf: () => drawn++, wave: () => () => 0.5, inner: () => 1 },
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
process.stdout.write(JSON.stringify([sky, all, ridged, unpainted]));
"""
    )
    cloud_step, cloud_all, ridge_step, unpainted = out
    assert cloud_all > 2000 and cloud_step <= 250
    assert ridge_step <= 10
    assert 0 < unpainted <= 250  # each part is painted before its turn ends, not left for the hand-over



@needs_node
def test_the_homes_walls_and_gardens_are_painted_a_part_at_a_time():
    #: L-general-10150: a room's wall was one 440 to 510 ms task at 4x, and is seven or eight parts of 112 ms at the most.
    rooms = frontend_text("js/screensaver-rooms.js")
    wall = rooms[rooms.index("function* wall(") : rooms.index("function windowFrame(")]
    garden = rooms[rooms.index("const garden = (kind) =>") : rooms.index("screensaverPaint.rooms = {")]
    out = _node(
        """
let drawn = 0, painted = 0;
const P = new Proxy({ raster: () => { painted = drawn; }, wave: () => () => 0.5, inner: () => 1 }, { get: (t, k) => t[k] ?? (() => { drawn += 1; }) });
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
  let [parts, most, before, late] = [1, 0, drawn, 0];
  while (!steps.next().done) { parts += 1; late = Math.max(late, drawn - painted); most = Math.max(most, drawn - before); before = drawn; }
  return [parts, most, late];
};
process.stdout.write(JSON.stringify([go(wall(ctx, roll, 2000, "living")), go(garden(0)(ctx, roll, 1520, 480))]));
"""
    )
    (wall_parts, wall_most, wall_late), (garden_parts, _, garden_late) = out
    assert wall_parts >= 8 and wall_most <= 40
    assert garden_parts >= 4
    assert wall_late == garden_late == 0  # painted before each turn ends, not left for the hand-over
