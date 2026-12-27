"""A scene is painted in pieces, each a task of its own (L-general-6801): Sky's clouds were one task of half a second
on a slow computer. The scenes' own files run in node over a canvas that only counts."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
RUN = r"""
const fs = require('fs'), vm = require('vm');
let calls = 0;
const ctx = () => new Proxy({}, { get: (on, key) => (key in on ? on[key] : key === 'getTransform' ? () => ({ a: 1 }) : /^create/.test(String(key))
  ? () => ({ addColorStop() {} }) : (...a) => {
    calls += /^(fill|stroke|fillRect|drawImage)$/.test(String(key)) ? 1 : 0;
    void a;
  }), set: (on, key, value) => { on[key] = value; return true; } });
const box = { console, Math, Array, Object, Number, String, Float32Array, Int32Array, Uint32Array, Map, Set, prefs: { json: (_, usual) => usual },
  document: { createElement: () => ({ getContext: ctx }), addEventListener() {}, hidden: false }, performance, setTimeout, clearTimeout, MessageChannel,
  AvatarKit: { nameMarkMotionStill: () => false } };
box.window = box; box.screensaverPlaces = {}; vm.createContext(box);
const text = (name) => fs.readFileSync(`${process.argv[1]}/screensaver-${name}.js`, 'utf8');
for (const name of ['paint', 'life', 'travel', 'land', 'sky', 'night', 'hills']) vm.runInContext(text(name), box);
const P = box.screensaverPaint;
const most = {};
for (const id of ['sky', 'night', 'dusk']) {
  const kit = { seed: 4242, t: 0, roll: P.dice(4242 ^ 0x5bd1), size: [1600, 1000], cells: P.cells || {}, run: {}, rec: {}, cam: { x: 0, y: 0 }, pictures: {},
    world: { night: 0, dark: 0, moonPicture: () => ({}) }, tint: (c) => c, back: {}, front: {} };
  for (const [name, w, h, draw] of box.screensaverPlaces[id](kit).paint(kit)) {
    const pieces = draw(ctx(), P.dice(1), w, h);
    let more = Boolean(pieces?.next);
    do {
      calls = more ? 0 : calls;
      if (more) more = !pieces.next().done;
      if (!/^(low|mid|near|ridge|slope)/.test(name)) { calls = 0; continue; }
      most[`${id} ${name}`] = Math.max(most[`${id} ${name}`] || 0, calls);
    } while (more);
  }
}
//: The painter itself: no two pieces in one task.
const whole = fs.readFileSync(`${process.argv[1]}/screensaver.js`, 'utf8');
const from = whole.indexOf('  const SLICE = ');
const painter = whole.slice(from, whole.indexOf('\n  }\n', from) + 5);
let task = 0; let [alone, was] = [true, -1];
const ticking = setInterval(() => {}, 1000);
const spy = () => { alone &&= was !== task; was = task; };
const channel = class { constructor() { const c = new MessageChannel(); this.port2 = c.port2; const real = c.port1;
  this.port1 = { close: () => real.close(), set onmessage(fn) { real.onmessage = () => { task += 1; fn(); }; } }; } };
const kit = { seed: 1, stages: [], pace: { full: 1 }, view: { clientHeight: 1000 }, pictures: {}, run: { on: true, ends: [] },
  back: { picture: () => ({}) }, front: { picture: () => ({}) },
  place: { paint: () => [['clouds', 10, 10, function* () { for (let i = 0; i < 6; i += 1) { spy(); yield; } }]] } };
const painted = new Function('clamp', 'sheet', 'cloth', 'dice', 'afterFrames', 'MessageChannel', `${painter}; return painted;`)(
  (v) => v, () => ({}), () => ({ ctx: {}, canvas: {} }), () => Math.random, (fn) => setImmediate(() => { task += 1; fn(); }), channel);
painted(kit).then((done) => { kit.run.ends.forEach((fn) => fn()); clearInterval(ticking); console.log(JSON.stringify({ most, alone, done })); });
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_heavy_picture_is_drawn_a_piece_to_a_task() -> None:
    run = subprocess.run(["node", "-e", RUN, str(JS)], capture_output=True, text=True, timeout=60, check=False)
    assert run.returncode == 0, run.stderr[-900:]
    seen = json.loads(run.stdout)
    assert seen["done"] and seen["alone"], "two pieces were drawn in one task"
    clouds = {name: n for name, n in seen["most"].items() if name.startswith("sky ")}
    assert len(clouds) == 3 and max(clouds.values()) <= 400, clouds  # 2,240 soft discs in one go before
    trees = {name: n for name, n in seen["most"].items() if not name.startswith("sky ")}
    assert len(trees) == 6 and max(trees.values()) < 6000, trees  # 66,000 in one go before
