"""Source text: the buttons are wired in a lazy pane no node run builds; the encoding itself is run.

A look saved as a picture reads back (L-ui-modernisation-8501): the line is drawn as squares
along the bottom edge, so a resized copy still reads."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SOURCE = (ROOT / "frontend" / "js" / "look-picture.js").read_text(encoding="utf-8")


def _run(body: str) -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    script = "const settingsLook = {}; const window = {};\n" + SOURCE + "\n" + body
    done = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


#: Paint the rows into a `width`-wide picture and read it back the way a decoded file is read.
PAINT = """
const { rows, read, cols } = settingsLook.picture;
const grid = rows(LINE);
const read_at = (width) => {
  const cell = width / cols;
  const height = Math.round(width / 2) + Math.round(grid.length * cell);
  const dark = (x, y) => {
    const r = Math.floor((height - y) / cell);
    return !!(grid[r] && grid[r][Math.floor(x / cell)]);
  };
  return read((x, y) => (dark(x, y) ? 0 : 255), width, height);
};
"""


@pytest.mark.parametrize("width", [1200, 900, 600, 1111])
def test_the_line_reads_back_at_any_width(width):
    line = "Tessellate look: theme=dark palette=fjord note=%C3%A9%E2%9C%93 " + "a=1 " * 150
    out = _run(f"const LINE = {json.dumps(line)};{PAINT}console.log(JSON.stringify(read_at({width})))")
    assert json.loads(out) == line


def test_a_picture_with_no_look_or_a_damaged_one_reads_as_nothing():
    body = (
        'const LINE = "Tessellate look: theme=dark";' + PAINT
        + "const plain = read(() => 255, 1200, 800);"
        + "grid[1][3] = grid[1][3] ? 0 : 1;"
        + "console.log(JSON.stringify([plain, read_at(1200)]))"
    )
    assert json.loads(_run(body)) == [None, None]


def test_the_buttons_offer_it():
    page = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    assert 'id="look-picture"' in page and "image/png" in page
    controls = (ROOT / "frontend" / "js" / "settings-controls-appearance.js").read_text(encoding="utf-8")
    assert '"look-picture"' in controls and "/js/look-picture.js" in controls
