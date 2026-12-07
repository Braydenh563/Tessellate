"""Source text (the effect needs a browser): the Show switches redraw the map.

Owner report 2026-12-07: "The show buttons on the graph options dont do
anything". `graphShowSwitched` counted nodes through `GC.s`, the kit's bag of
shared tokens, which has no `nodes`; it threw before `renderGraph()` ran, so
every Show switch changed its checkbox and nothing else. Measured in the app
(sweep of the eight switches, 2026-12-07): 0 requests and 58 nodes before;
a `/graph` request per switch and 58 to 92 nodes after.
"""

from __future__ import annotations

import re
from pathlib import Path

LEGEND = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "graph-canvas-legend.js").read_text(encoding="utf-8")


def _switched_body() -> str:
    at = LEGEND.index("async function graphShowSwitched")
    return LEGEND[at : LEGEND.index("\n  }\n", at)]


def test_show_switch_counts_the_tab_surface_not_the_kit_bag() -> None:
    body = _switched_body()
    assert "gcTab.nodes.length" in body and "gcTab.edges.length" in body
    assert not re.search(r"\bGC\.s\.(nodes|edges)\b", LEGEND)


def test_show_switch_renders_before_it_judges() -> None:
    body = _switched_body()
    assert body.index("await renderGraph()") < body.index("shown()", body.index("await renderGraph()"))
