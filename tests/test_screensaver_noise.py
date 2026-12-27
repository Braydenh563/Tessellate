"""The sky's noise picture: made in steps before the first frame, so no turn waits for all of it; the pixels must not move."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SCRIPT = """
const src = require('fs').readFileSync(process.argv[1], 'utf8');
globalThis.screensaverPaint = { dice: (s) => () => { s = (s * 1103515245 + 12345) >>> 0; return (s % 100000) / 100000; } };
globalThis.window = globalThis;
(0, eval)(src);
const seen = [];
const gl = new Proxy({}, { get: (_, name) => (name === 'texImage2D' ? (...a) => seen.push(a.at(-1)) : /^[A-Z_0-9]+$/.test(String(name)) ? 1 : () => ({})) });
const canvas = () => ({ getContext: () => gl, addEventListener() {}, width: 1, height: 1 });
(async () => {
  const [one, two] = [0, 1].map(() => screensaverPaint.stage(canvas()));
  const atOnce = seen.length;
  const turns = [0, 0];
  const share = (i) => async () => { turns[i] += 1; await null; return true; };
  await Promise.all([one.grained(share(0)), two.grained(share(1))]);
  const hash = (one) => require('crypto').createHash('sha256').update(one).digest('hex').slice(0, 16);
  const [drawn, before] = [seen.map(hash), turns[0] + turns[1]];
  one.make();
  await one.grained(share(0));
  process.stdout.write(JSON.stringify({ atOnce, turns: before, drawn, again: [seen.length, turns[0] + turns[1] - before] }));
})();
"""


@pytest.fixture(scope="module")
def noise() -> dict:
    path = ROOT / "frontend" / "js" / "screensaver-stage.js"
    return json.loads(subprocess.run(["node", "-e", SCRIPT, str(path)], capture_output=True, text=True, timeout=60, check=True).stdout)


def test_the_noise_picture_is_the_same_pixels(noise: dict) -> None:
    assert noise["drawn"] == ["559f69af596b92f3"] * 2


def test_a_stage_is_made_without_it_and_a_turn_can_end_between_its_steps(noise: dict) -> None:
    """Made whole as the stage was, it was 80 ms of a start's first task at a quarter of the speed (L-general-10850)."""
    assert noise["atOnce"] == 0
    assert 10 <= noise["turns"] <= 14, "five octaves, two planes: made once, by the two stages between them"
    assert noise["again"] == [3, 0], "a context that is back is given the same picture, not another"
