"""Source text: the legend's height is CSS over chips the browser lays out; `legend.js` in the agent's
scratch dir measured it. L-graph-68: on a phone the legend shows whole rows.

Measured before at 390x844 touch on 2,000 notes: `#graph-legend` 328x67 (max-height 5.2em) over
chips 44 px tall (`--target-min` on a coarse pointer, 6.4 px apart), so it showed one row of three
categories and 16 px of the next, cut in half. A coarse or narrow legend is two whole chip rows tall.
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


def test_a_touch_legend_is_two_whole_chip_rows_tall() -> None:
    blocks = _media_blocks(CSS, "(pointer: coarse)")
    rule = next((b for b in blocks if ".graph-legend-row #graph-legend {" in b), "")
    assert rule, "no coarse-pointer rule bounds the legend by its chip rows"
    body = rule[rule.index(".graph-legend-row #graph-legend {") :]
    body = body[: body.index("}")]
    assert "max-height: calc(2 * var(--target-min) + 0.4rem);" in body
    assert "scroll-snap-type: y mandatory;" in body


def test_a_scrolled_legend_stops_on_a_whole_row() -> None:
    blocks = _media_blocks(CSS, "(pointer: coarse)")
    assert any(re.search(r"\.graph-legend-row #graph-legend > \* \{\s*scroll-snap-align: start;", b) for b in blocks)
