"""Source text: the geometry is measured in the running app (mapactions.js: 0 overlaps at 1440, 1366 and 390);
this does the same sum from the rules, since a browser is not available to the suite.

The calm look's levels are 56 board pixels apart, and the + and link buttons were placed for 76, so from half
zoom down they lay on the neighbouring topic."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
THEME = (ROOT / "frontend" / "js" / "whiteboard-map-theme.js").read_text(encoding="utf-8")
NODE = (ROOT / "frontend" / "js" / "whiteboard-map-node.js").read_text(encoding="utf-8")

BOARD = ":is(#whiteboard-container, .wb-embed)"
CALM = "[data-look=calm]:not([data-flow=down]) > .wb-map-actions"


def _rule(selector: str) -> str:
    found = re.search(re.escape(selector) + r" \{\n(.*?)\n\}", CSS, re.S)
    assert found, selector
    return found.group(1)


def test_the_buttons_fit_the_calm_gap_at_half_zoom() -> None:
    gap = int(re.search(r"calm: Object\.freeze\(\{ breadth: \d+, depth: (\d+)", THEME).group(1))
    offset = int(re.search(r"right: calc\(100% \+ (\d+)px\);", _rule(f"{BOARD} .wb-map-node{CALM}")).group(1))
    zoom = 0.5
    #: The drawn widths at half zoom: a finger's 44px scaled by the 1.2 floor, a mouse's 28px at 24/28 of 1/zoom.
    for width in (44 * 1.2, 28 * 24 / 28 / zoom):
        assert (offset + width) * zoom <= gap * zoom


def test_below_half_zoom_a_childless_topic_takes_the_plus_on_its_open_side() -> None:
    assert 'el.classed("wb-map-leaf", children.length === 0);' in NODE
    leaf = _rule(f"{BOARD}[data-wb-zoom-far] .wb-map-node.wb-map-leaf{CALM}")
    assert "right: auto;" in leaf and "left: calc(100% + " in leaf
    mirrored = _rule(f"{BOARD}[data-wb-zoom-far] .wb-map-node-mirrored.wb-map-leaf{CALM}")
    assert "left: auto;" in mirrored and "right: calc(100% + " in mirrored


def test_a_topic_drawn_leftward_keeps_its_buttons_on_its_parent_side() -> None:
    rule = _rule(f"{BOARD} .wb-map-node-mirrored{CALM}")
    assert "right: auto;" in rule and "left: calc(100% + 2px);" in rule
