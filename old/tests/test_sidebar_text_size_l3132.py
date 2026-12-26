"""Source text: the width is computed by the browser from the style sheet and script.

L-general-3132: a sidebar's width grows with larger text (260px cut category
names at 200% text), still held to its share of the window."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from pathlib import Path

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.mark.parametrize("font,window,fitted", [(16, 1440, 260), (32, 1440, 490), (32, 2560, 520), (12, 1440, 260)])
def test_the_fitted_width_follows_the_text_size(font, window, fitted):
    found = re.search(r"  function sidebarFittedWidth\(saved\) \{.*?\n  \}\n", (Path(__file__).resolve().parents[1] / "frontend/js/sidebar-resize.js").read_text(encoding="utf-8"), re.S)
    js = f"""
const SIDEBAR_MIN = 180, SIDEBAR_VIEWPORT_SHARE = 0.24, SIDEBAR_TABLET_MAX = 192, SIDEBAR_TABLET_BAND = "band";
const window = {{ innerWidth: {window}, matchMedia: () => ({{ matches: false }}) }};
const document = {{ documentElement: null }}, textScale = () => Math.max(1, {font} / 16), getComputedStyle = () => ({{ fontSize: "{font}px" }});
{found.group(0)}
console.log(sidebarFittedWidth(260));
"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30, check=True)
    assert int(out.stdout) == fitted
