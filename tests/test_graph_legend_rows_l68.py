"""Source text: the legend's height is CSS over chips the browser lays out; `legend.js` in the agent's
scratch dir measured it. L-graph-68 made the phone legend two whole rows; L-graph-2137 replaced that with one sideways row.

Measured before at 390x844 touch on 2,000 notes: `#graph-legend` 328x67 (max-height 5.2em) over
chips 44 px tall (`--target-min` on a coarse pointer, 6.4 px apart), so it showed one row of three
categories and 16 px of the next, cut in half. Then two whole rows (L-graph-68), now one sideways row.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend/css/graph-lazy.css").read_text()


def _media_blocks(css: str, query: str) -> list[str]:
    blocks = []
    for found in re.finditer(r"@media ([^{]+)\{", css):
        if query not in found.group(1):
            continue
        depth, i = 1, found.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        blocks.append(css[found.end() : i - 1])
    return blocks


def test_a_touch_legend_is_one_sideways_row() -> None:
    """L-graph-2137 replaces L-graph-68's two vertical rows: 12 entries were 246 px in 94, three out of reach.
    (Its `animation: none` cancelled the two-row fade, gone with the second row on 2026-12-22.)"""
    blocks = _media_blocks(CSS, "(pointer: coarse)")
    rule = next((b for b in blocks if ".graph-legend-row #graph-legend {" in b), "")
    assert rule, "no coarse-pointer rule sets the legend row"
    body = rule[rule.index(".graph-legend-row #graph-legend {") :]
    body = body[: body.index("}")]
    for line in ("flex-wrap: nowrap;", "overflow-x: auto;", "overflow-y: hidden;", "max-height: none;"):
        assert line in body, line
    assert "scroll-snap" not in CSS.split("L-graph-2137")[1].split("The Generate from path")[0]


def test_the_legend_is_the_scroll_row_recipe_and_wired() -> None:
    html = (ROOT / "frontend/surfaces/graph.html").read_text()
    assert 'id="graph-legend" class="recent edge-fade scroll-row"' in html
    js = (ROOT / "frontend/js/graph-canvas-legend.js").read_text()
    assert "edgeFadeWire(legend)" in js and "graphLegendWire(document" in (ROOT / "frontend/js/graph-canvas-render.js").read_text()
