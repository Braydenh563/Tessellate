"""Source text: the flattener runs in node on the extracted function, the call site is a string check.

L-whiteboard-1906: a link meets a circle's outline, not its centre.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend/js"
SRC = (JS / "whiteboard-connectors.js").read_text()
SHAPES = (JS / "whiteboard-shapes.js").read_text()


def _fn() -> str:
    start = SHAPES.index("wbPathPolyline.flat = function")
    return SHAPES[start : SHAPES.index("\n};\n", start) + 4]


def _flat(d: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    out = subprocess.run(
        [node, "-e", "const wbPathPolyline = () => 0;" + _fn() + f"console.log(JSON.stringify(wbPathPolyline.flat({json.dumps(d)})));"],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def test_a_circle_of_two_arcs_stays_on_its_circle():
    segs = _flat("M 696 298 a 70 70 0 1 0 140 0 a 70 70 0 1 0 -140 0")
    pts = [(s[2], s[3]) for s in segs]
    assert len(pts) >= 24
    for x, y in pts:
        assert abs(((x - 766) ** 2 + (y - 298) ** 2) ** 0.5 - 70) < 0.5
    assert max(abs(y - 298) for _, y in pts) > 69  # not its own diameter


def test_a_cubic_is_sampled_not_chorded():
    segs = _flat("M 0 0 C 0 100 100 100 100 0")
    assert len(segs) == 12 and max(s[3] for s in segs) > 70


def test_the_ray_helper_uses_the_flat_version():
    assert "wbPathPolyline.flat(parsed.d)" in SRC
