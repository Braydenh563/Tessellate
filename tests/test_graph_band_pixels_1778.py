"""Source text: part of this reads the shipped script, whose effect needs a browser this suite does not run; what was measured in the app is below.

L-general-1778: at the owner's 2560x1504 and dpr 2 the Graph warm painted 8 bands of 12 times the
pixels each was sized for; its timer tasks ran 34 to 300 ms at 4x CPU and held the next tab switch.
After: 89 bands of 10 to 31 ms at 4x (a build's first band, which sizes the canvas, about 200).
"""

from __future__ import annotations

import shutil
import subprocess

import pytest

from tests._js_scope import canvas_text

JS = canvas_text()


def _fn(name: str) -> str:
    a = JS.index(f"function {name}(")
    return JS[a : JS.index("\n}\n", a) + 2]


def _bands(w: int, h: int, dpr: int) -> int:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = f"const GC_SLICE_BANDS = 8;\n{_fn('gcBands')}\nconsole.log(gcBands({{ dims: {{ w: {w}, h: {h} }}, dpr: {dpr} }}));"
    out = subprocess.run([node, "-e", src], capture_output=True, text=True, timeout=30, check=True)
    return int(out.stdout.strip())


def test_a_band_keeps_about_the_pixels_of_a_1440x900_band():
    assert _bands(1440, 900, 1) == 8
    assert _bands(1280, 752, 1) == 8
    n = _bands(2560, 1504, 2)
    assert n >= 85
    assert 2560 * 1504 * 4 / n <= 1440 * 900 / 8 * 1.01


def test_both_band_painters_use_the_build_count_not_the_constant():
    for name in ("gcRestBuild", "gcLayerBand"):
        body = _fn(name)
        assert "/ b.n)" in body and "/ GC_SLICE_BANDS)" not in body, name
    assert "n: gcBands(s)" in _fn("gcRestBuild")
    assert "b.n ||= gcBands(s)" in _fn("gcLayerBand")
