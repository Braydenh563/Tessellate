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
    """Source text: the throw needs a browser to see; the sweep numbers are above."""
    body = _switched_body()
    assert "gcTab.nodes.length" in body and "gcTab.edges.length" in body
    assert not re.search(r"\bGC\.s\.(nodes|edges)\b", LEGEND)


def test_show_switch_renders_before_it_judges() -> None:
    """Source text: the toast compares counts, so it must read them after the redraw."""
    body = _switched_body()
    assert body.index("await renderGraph()") < body.index("shown()", body.index("await renderGraph()"))


def test_sidebar_fold_toggle_ring_is_drawn_inside_its_clipping_heading() -> None:
    """The fold toggle lives in an `overflow: hidden` h2; an outside ring lost
    4px on its left, top and bottom (keyboard focus, 1440 and 1000, measured
    2026-12-07: cut 4/4/4 before, 0 after, 37 focus stops swept on Ask)."""
    css = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "sidebar-folds-lazy.css").read_text(encoding="utf-8")
    assert re.search(r"\.sidebar-fold-toggle:focus-visible\s*\{[^}]*outline-offset:\s*-2px", css)
