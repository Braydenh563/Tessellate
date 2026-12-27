"""Source text: the handlers are wired on a settings body only a browser builds; the helper itself is run in node.

L-general-8555: a text size, font or density press is painted before the page is restyled.

Every size is in rem, so a new root size restyles the whole page (about a second at 4x CPU on
2,000 notes). The press shows its choice first; the page changes once that frame is painted.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = (Path(__file__).parents[1] / "frontend/js/settings-controls-appearance.js").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_nothing_restyles_before_the_press_is_painted():
    start = SRC.index("  function applyAfterPress()")
    helper = SRC[start : SRC.index("\n  }\n", start) + 4]
    script = f"""
const log = []; let later;
const renderAppearance = () => log.push("drawn");
const applyAppearance = () => log.push("applied");
const afterFrames = (fn) => {{ later = fn; }};
const setTimeout = (fn) => fn();
{helper}
applyAfterPress(); const now = [...log]; later();
console.log(JSON.stringify([now, log]));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    assert json.loads(out.stdout) == [[], ["applied", "drawn"]]


def test_the_text_size_button_shows_its_choice_at_the_press():
    # Source text: the buttons are built from the settings body.
    start = SRC.index("#fontsize-seg button")
    assert SRC.index("setActiveChoice(", start) < SRC.index("applyAfterPress();", start)


@pytest.mark.parametrize("control", ["#fontsize-seg button", 'wire("font-seg")', 'wire("density-seg")', '"read-leading", "read-measure"'])
def test_every_control_that_restyles_the_whole_page_waits_for_the_paint(control):
    # Source text: the handlers are wired on a settings body that only a browser builds.
    start = SRC.index(control)
    handler = SRC[start : SRC.index("applyAfterPress();", start) + len("applyAfterPress();")]
    assert "applyAppearance();" not in handler
