"""Source text: node lays out no panel, so its height is read from the sheet; the fit itself runs here.

Options and Help float over the map: no layout's fit depends on them (the owner, 2026-12-22: "the ark
view and other views dont re adjust to fit the screen properly if I close th eoptions panel like the
force layout does. idk if the layout should even adjust based on if the options panel is open or not").

Measured before at 2000x1000: a layout picked with Options open kept the panel's inset after it closed
(tree x 466 to 292, radial 940 to 766, arc k 0.501 to 0.404, matrix 750 to 576), force -351 to -212.
Runs the real `gcFitInsets` and `gcOverlayBoxes` on a stand-in page with the panel open and shut."""

import json
import re
import subprocess

from tests._css_paths import css_text
from tests._js_scope import canvas_text
from tests._repo_files import ROOT

JS = canvas_text()


def _run(open_panels: bool, waiting: int = 0) -> dict:
    code = JS[JS.index("const GC_FIT_OVERLAYS = [") : JS.index("function gcRefitForPanels(")]
    page = {"#graph-card > .graph-overlay > .dock": [0, 0, 1000, 48], "#graph-minimap": [820, 480, 990, 590]}
    if open_panels:
        page |= {"#graph-options": [660, 56, 990, 380], "#graph-help-panel": [660, 56, 990, 300]}
    script = f"""
const page = {json.dumps(page)};
const rect = ([left, top, right, bottom]) => ({{ left, top, right, bottom, width: right - left, height: bottom - top }});
const document = {{ querySelector: (q) => page[q] ? {{ hidden: false, getClientRects: () => [1], getBoundingClientRect: () => rect(page[q]) }} : null }};
const s = {{ fitCheck: {waiting}, size: "full", dims: {{ w: 1000, h: 600 }}, canvas: {{ getBoundingClientRect: () => rect([0, 0, 1000, 600]) }} }};
let gcTab = s;
{code}
console.log(JSON.stringify({{ dots: gcFitInsets(s), band: gcFitInsets(s, true), names: gcOverlayBoxes(s, {{ x: 0, y: 0, k: 1 }}).length }}));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_the_fit_is_the_same_with_the_panels_open_or_shut():
    shut, opened = _run(False), _run(True)
    assert opened["dots"] == shut["dots"]
    assert opened["band"] == shut["band"]
    assert shut["dots"]["top"] > 48  # the dock is still counted


def test_a_name_still_keeps_out_from_under_an_open_panel():
    assert _run(True)["names"] == _run(False)["names"] + 2


def test_a_fit_is_balanced_on_the_same_names_with_the_panel_open() -> None:
    """The balance after a fit centres on the names drawn; with the panel's box blocking names it measured
    fewer: radial picked with Options open sat 32 px right of the same pick with it shut at 1024x768."""
    assert _run(True, waiting=2)["names"] == _run(False, waiting=2)["names"]


def test_under_1100_the_open_panel_takes_at_most_two_fifths_of_the_map():
    """L-graph-2700. Read from the sheet, since node lays nothing out: floating, the panel is in front of notes
    (arc 15 of 45 at 1024x768 under 290 px of it), so on a small window it is capped lower and scrolls."""
    css = css_text()
    base = css.index(".graph-overlay .graph-options {\n")
    cap = re.search(r"@media \(max-width: 1099\.98px\) \{\s*\.graph-overlay \.graph-options \{\s*max-height: max\(12rem, 40%\);\s*\}", css)
    assert cap and cap.start() > base


def test_one_section_is_open_at_a_time():
    folds = re.findall(r"<details[^>]*graph-options-fold[^>]*>", (ROOT / "frontend/surfaces/graph.html").read_text(encoding="utf-8"))
    assert len(folds) > 1 and all('name="graph-options-fold"' in fold for fold in folds)
