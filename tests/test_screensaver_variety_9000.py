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
const line = (seed) => { const kit = { seed, t: 0, roll: box.screensaverPaint.dice(seed) }; return box.screensaverPaint.trainLine(kit, box.screensaverPaint.travel(kit).rolls('line')); };
const runs = Array.from({ length: 200 }, (_, i) => line(i * 7919 + 1));
const count = {}; for (const one of runs) count[one.name] = (count[one.name] || 0) + 1;
console.log(JSON.stringify({ count, same: JSON.stringify(line(5).homes) === JSON.stringify(line(5).homes), names: [...new Set(runs.map((one) => one.pictures.map(([name]) => name).join()))],
  lamps: runs.filter((one) => one.name === 'coast').map((one) => one.homes.flat().filter((house) => house.lamp).length) }));
"""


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
