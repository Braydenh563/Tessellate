"""Source text: the margin and caption need a canvas; the numbers are in HISTORY. L-graph-2136: the Matrix caption sits under the grid and the margin holds a group name and its count."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path("frontend/js/graph-matrix.js").read_text()


def _frame(extent: int, w: int = 1422, h: int = 801) -> list:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    a = JS.index("function framePoints(")
    fn = JS[a : JS.index("\n  }\n", a) + 4]
    consts = "".join(
        f"const {n} = {JS.split(f'const {n} = ')[1].split(';')[0]};\n" for n in ("NAME_W", "CAPTION_PX", "LABEL_PX")
    )
    src = f"{consts}{fn}\nconst m = {{}}; const f = framePoints({extent}, {w}, {h}, m);\nconsole.log(JSON.stringify({{ f, m }}));"
    return json.loads(subprocess.run([node, "-e", src], capture_output=True, text=True, check=True).stdout)


def test_margin_is_screen_deep_not_fixed_world():
    # 2,190 world units across 801 px: the scale is about 0.3, so 84 px of name is 280 world units.
    out = _frame(2190)
    assert out["m"]["margin"] > 190
    assert out["f"][0]["x"] == out["f"][0]["y"] == -out["m"]["margin"]


def test_caption_room_is_below_the_grid():
    out = _frame(2190)
    assert out["f"][1]["y"] > 2190 + 10 + 34
    assert out["f"][0]["y"] > -out["f"][1]["y"]  # no longer a 28-unit strip over the names


def test_caption_is_drawn_under_the_grid_and_the_count_is_in_the_room():
    assert "ctx.fillText(said, -(m.margin || NAME_W), m.extent + 10 + 20 / k)" in JS
    assert "- tail.length" in JS and "NAME_W - 14 / k" not in JS
