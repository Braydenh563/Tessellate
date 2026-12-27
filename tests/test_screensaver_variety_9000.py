"""Source text: the scenes' own files run in node with no canvas, as a browser would show one run of many.

A place is not the same every time (owner, 2026-12-26): the run's seed picks what is in it, and one seed is one place."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
RUN = """
const fs = require('fs'), vm = require('vm');
const box = { console, Math, Array, Object, Number, String, Float32Array, Uint32Array, Map, Set, document: { createElement: () => ({}) } };
box.window = box; vm.createContext(box);
for (const f of ['paint', 'life', 'travel', 'train-land']) vm.runInContext(fs.readFileSync(process.argv[1] + '/screensaver-' + f + '.js', 'utf8'), box);
const line = (seed) => { const kit = { seed, t: 0, roll: box.screensaverPaint.dice(seed) };
  return box.screensaverPaint.trainLine(kit, box.screensaverPaint.travel(kit).rolls('line')); };
const runs = Array.from({ length: 200 }, (_, i) => line(i * 7919 + 1));
const count = {}; for (const one of runs) count[one.name] = (count[one.name] || 0) + 1;
console.log(JSON.stringify({ count, same: JSON.stringify(line(5).homes) === JSON.stringify(line(5).homes),
  names: [...new Set(runs.map((one) => one.pictures.map(([name]) => name).join()))],
  lamps: runs.filter((one) => one.name === 'coast').map((one) => one.homes.flat().filter((house) => house.lamp).length) }));
"""

KINDS = """
const fs = require('fs'), vm = require('vm');
const box = { console, Math, Array, Object, Number, String, Float32Array, Int32Array, Uint32Array, Map, Set,
  prefs: { json: (_, usual) => usual }, document: { createElement: () => ({}) } };
box.window = box; box.screensaverPlaces = {}; vm.createContext(box);
const load = (name) => vm.runInContext(fs.readFileSync(process.argv[1] + '/' + name + '.js', 'utf8'), box);
['screensaver-paint', 'screensaver-life', 'screensaver-travel', 'graph-3d-shape'].forEach(load);
box.screensaverPaint.art = () => ({ again() {}, step() {}, draw() {} });
['screensaver-nature', 'screensaver-galaxy', 'screensaver-sea', 'screensaver-deep'].forEach(load);
const run = (id, seed) => box.screensaverPlaces[id]({ seed, t: 0, roll: box.screensaverPaint.dice(seed ^ 0x5bd1), size: [1366, 1000],
  cells: {}, run: {}, rec: {}, cam: { x: 0, y: 0 }, pictures: {}, world: { night: 0, dark: 0 } }).S;
const seeds = Array.from({ length: 60 }, (_, i) => i * 7919 + 1);
const out = { rain: {}, galaxy: {}, seas: {}, wild: 0 };
for (const seed of seeds) {
  const [rain, galaxy] = [run('rain', seed), run('galaxy', seed)];
  out.rain[rain.view] = (out.rain[rain.view] || 0) + 1; out.galaxy[galaxy.kind] = (out.galaxy[galaxy.kind] || 0) + 1;
  const deep = run('deep', seed); const name = deep.sea + ' ' + deep.begins.pic; out.seas[name] = 1;
  for (const all of [galaxy.notes.from, galaxy.dust.from]) for (const v of all) if (!(Math.abs(v) < 1.35)) out.wild += 1;
}
out.same = JSON.stringify(run('rain', 9).lights) === JSON.stringify(run('rain', 9).lights)
  && String(run('galaxy', 9).notes.from) === String(run('galaxy', 9).notes.from);
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_rain_the_galaxy_and_the_sea_are_another_each_time() -> None:
    done = subprocess.run(["node", "-e", KINDS, str(JS)], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr[-800:]
    seen = json.loads(done.stdout)
    assert set(seen["rain"]) == {"street", "towers", "harbour", "garden"}, seen["rain"]
    assert set(seen["galaxy"]) == {"orbits", "spiral", "barred", "ring", "cluster", "pair"}, seen["galaxy"]
    assert {one.split()[0] for one in seen["seas"]} == {"lagoon", "blue", "green", "violet", "gold"}
    assert len(seen["seas"]) > 25, sorted(seen["seas"])  # another water over another wreck, reef or ruin
    assert not seen["wild"]  # no star off the picture, and none that is not a number
    assert seen["same"]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_train_runs_on_another_line_each_time() -> None:
    done = subprocess.run(["node", "-e", RUN, str(JS)], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr[-800:]
    seen = json.loads(done.stdout)
    assert set(seen["count"]) == {"farmland", "coast", "mountains", "desert", "city"}
    assert min(seen["count"].values()) >= 20, seen["count"]  # none of them is a rarity
    assert seen["same"]  # one seed is one place: a resize or a lost context paints it again
    assert len(seen["names"]) == 1  # the same pictures by name on every line, so all cost alike
    assert set(seen["lamps"]) == {1}  # one lighthouse to a coast


BORROWED = """
const fs = require('fs'), vm = require('vm');
const state = { bgHolds: { most: 0.2 } }, seen = [];
const style = { fps: 20, pixelDensity: 1, background: 'keep', init: () => seen.push(state.bgHolds), frame: () => seen.push(state.bgHolds) };
const box = { Math, Object, BgArtKit: { state, bgArtFrameRate: () => 20, BG_ART_BUILDERS: { any: (p, ctx) => { seen.push(state.bgHolds); starts.push(ctx.start); return style; } } },
  screensaverPaint: { cloth: () => ({ canvas: { getContext: () => ({ setTransform() {} }) } }) } };
const starts = [];
box.window = box; vm.createContext(box);
vm.runInContext(fs.readFileSync(process.argv[1] + '/screensaver-art.js', 'utf8'), box);
const kit = { size: [1366, 1000], seed: 5, unit: 1, run: {}, pictures: {} };
for (const turn of [0, 1]) { const one = box.screensaverPaint.art(kit, 'any', { hue: 1, turn }); one.again(); one.step(0.05); }
console.log(JSON.stringify({ seen, starts, after: state.bgHolds }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_borrowed_background_is_in_its_own_colours_and_another_page_each_time() -> None:
    """The rule for words over the app's background dimmed every ink of a scene that borrowed one: white paper was grey."""
    run = subprocess.run(["node", "-e", BORROWED, str(JS)], capture_output=True, text=True, timeout=60, check=True)
    out = json.loads(run.stdout)
    assert out["seen"] and set(out["seen"]) == {None}
    assert out["after"] == {"most": 0.2}
    assert len(set(out["starts"])) == 2


def test_a_scene_that_is_a_background_asks_nothing_of_the_page() -> None:
    """Balloon morning read the page's theme for itself. A background is drawn in a thread that has no page, so it failed
    there without a word and was drawn on the page's own thread: 772 ms of every second, 6 once it had stopped."""
    text = (JS / "screensaver-list.js").read_text(encoding="utf-8")
    scenes = json.loads(text[text.index("= [") + 2 : text.rindex("]") + 1])
    files = {name for scene in scenes if scene.get("behind") for name in scene["files"]}
    assert len(files) > 20
    lines = [(name, line.strip()) for name in files for line in (JS / f"screensaver-{name}.js").read_text(encoding="utf-8").splitlines()]
    assert [one for one in lines if "document.documentElement" in one[1] and "!kit.run.behind" not in one[1]] == []


DARKLY = """
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[1] + '/screensaver-paint.js', 'utf8');
const lines = src.split('\\n').filter((l) => /const (BY_HOUR|lateNow|darkly) =/.test(l)).join('\\n');
class At extends Date { constructor() { super(2026, 0, 1, Number(process.argv[2]), 0); } }
const box = vm.createContext({ document: {}, Date: At, out: {} });
vm.runInContext(lines + "\\nfor (const hour of ['auto', 'passing', 'dawn', 'day', 'dusk', 'night', undefined]) out[hour] = darkly({ rec: { hour }, run: { behind: true } });", box);
console.log(JSON.stringify(box.out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("clock, late", [(3, True), (12, False), (21, True)])
def test_a_background_knows_day_from_night_with_no_page_at_every_hour_it_can_be_told(clock: int, late: bool) -> None:
    """"Now" and "Passing" were in no list of hours, so the scene asked a page that a drawing thread does not have."""
    run = subprocess.run(["node", "-e", DARKLY, str(JS), str(clock)], capture_output=True, text=True, timeout=60, check=True)
    assert json.loads(run.stdout) == {"auto": late, "passing": late, "dawn": False, "day": False, "dusk": True, "night": True, "undefined": late}


ROOMS = """
const fs = require('fs'), vm = require('vm');
const box = { console, Math, Array, Object, Number, String, Float32Array, Uint32Array, Map, Set, document: { createElement: () => ({}) } };
box.window = box; vm.createContext(box);
for (const f of ['paint', 'library-things']) vm.runInContext(fs.readFileSync(process.argv[1] + '/screensaver-' + f + '.js', 'utf8'), box);
const { dice, library } = box.screensaverPaint;
const room = (seed) => library.furnished(dice(seed), 3.4, 0.95);
const rooms = Array.from({ length: 300 }, (_, i) => room(i * 7919 + 1));
const drawn = Object.keys(library.painters(library.looked(dice(3))));
console.log(JSON.stringify({ rooms, drawn, sizes: Object.keys(library.SIZES), same: JSON.stringify(room(5)) === JSON.stringify(room(5)) }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_library_is_furnished_another_way_each_time() -> None:
    done = subprocess.run(["node", "-e", ROOMS, str(JS)], capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr[-800:]
    seen = json.loads(done.stdout)
    sets = [tuple(sorted(thing[0] for thing in room)) for room in seen["rooms"]]
    assert seen["same"] and len(set(sets)) > 200, len(set(sets))
    assert set(seen["drawn"]) == set(seen["sizes"]) == {name for one in sets for name in one}  # each piece is painted, and is met
    for room, names in zip(seen["rooms"], sets, strict=True):
        twice = {name for name in names if names.count(name) > 1}
        assert twice <= {"seat"}, twice
        assert {"cat", "dog"} & set(names)  # it is never a room with nobody in it
        assert all(abs(x) < 3.4 and 4 <= z <= 11 and way in (1, -1) for _, x, z, _, way in room), room
        assert [thing[2] for thing in room] == sorted((thing[2] for thing in room), reverse=True)  # the far ones first
