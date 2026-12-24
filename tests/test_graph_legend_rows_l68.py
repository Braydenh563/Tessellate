"""Source text: the legend's height is CSS over chips the browser lays out; `legend.js` in the agent's
scratch dir measured it. L-graph-68 made the phone legend two whole rows; L-graph-2137 made that one sideways row; since L-graph-2753 it folds.

Measured before at 390x844 touch on 2,000 notes: `#graph-legend` 328x67 (max-height 5.2em) over
chips 44 px tall (`--target-min` on a coarse pointer, 6.4 px apart), so it showed one row of three
categories and 16 px of the next, cut in half. Then two whole rows (L-graph-68), then one sideways row, now one row that folds.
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


def test_a_touch_legend_folds_like_the_desktop_one() -> None:
    """The intent, nothing out of reach, is kept another way (2026-12-22, L-graph-2753): the sideways row that L-graph-2137
    put here was 1,525 px of entries in 336, what the lines mean four swipes away. One 44 px row, then "12 more" opens
    the same surface as on a laptop."""
    assert not any(".graph-legend-row #graph-legend {" in b for b in _media_blocks(CSS, "(pointer: coarse)"))
    assert ".legend-folded" in CSS


def test_the_legend_is_the_scroll_row_recipe_and_wired() -> None:
    html = (ROOT / "frontend/surfaces/graph.html").read_text()
    assert 'id="graph-legend" class="recent edge-fade scroll-row"' in html
    js = (ROOT / "frontend/js/graph-canvas-legend.js").read_text()
    assert "edgeFadeWire(legend)" in js and "graphLegendWire(document" in (ROOT / "frontend/js/graph-canvas-render.js").read_text()
