"""A small Atlas mark in view moves while Avatar animation is Always, as the Guide says (L-general-12904).

The mark that starts its loops was set and taken off again in the same step for every face under 48 px, the size from which
a face also acts by itself. Measured in the running app, 1366 px, main thread: 42 ms a second for two such marks, 80 for
twelve, 226 for forty in one view (91 with the animation off).
"""

from __future__ import annotations

import json
import subprocess

from tests._live_server import serving

LOOK = """
const { boot } = require(process.env.SWEEPS + '/lib.js');
(async () => {
  const { page } = await boot({});
  const seen = await page.evaluate(async () => {
    document.documentElement.dataset.avatarMotion = 'always';
    const box = document.createElement('div');
    box.style.cssText = 'position:fixed;left:20px;top:20px;z-index:99999';
    const sizes = [20, 32, 56];
    box.append(...sizes.map((size) => nameMark('atlas', size)));
    document.body.append(box);
    const until = async (done) => {
      const end = performance.now() + 15000;
      while (!done() && performance.now() < end) await new Promise((r) => setTimeout(r, 50));
    };
    const loops = (mark) => document.getAnimations().filter((a) => a.animationName === 'atl-breathe' && mark.contains(a.effect.target)).length;
    const marks = [...box.children];
    await until(() => loops(marks[1]) && loops(marks[2]));
    const shown = marks.map(loops);
    box.style.top = '-900px';
    await until(() => !loops(marks[1]) && !loops(marks[2]));
    return { shown, away: marks.map(loops) };
  });
  console.log(JSON.stringify(seen));
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
"""


def test_a_small_mark_in_view_moves_and_one_out_of_view_does_not(tmp_path):
    with serving(tmp_path) as env:
        done = subprocess.run(["node", "-e", LOOK], env=env, capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stderr[-1500:]
    seen = json.loads(done.stdout.strip().splitlines()[-1])
    smallest, small, large = seen["shown"]
    assert small and large, seen
    assert smallest == 0, "a chat bubble's corner mark stays still"
    assert seen["away"] == [0, 0, 0]
