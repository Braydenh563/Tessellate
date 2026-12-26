"""L-graph-113: the selection bar sat over the top 46px of a fitted map and hid
notes (4 of 60 at 1440x900), so showing it refitted the map; that moved it 55px
as the bar came, and the next Shift-click missed (four clicks, one selected,
2026-12-22). The bar now stands on the key's line at the map's foot, a box every
fit already keeps clear: it hides no note and nothing moves."""

from __future__ import annotations

import re

from tests._app_js import frontend_text
from tests._js_scope import canvas_text

JS = canvas_text()
#: The bar's sheet loads with the graph, the key's with the page.
CSS = frontend_text("css/02-chat-graph.css") + frontend_text("css/graph-lazy.css")
HTML = frontend_text("surfaces/graph.html")


def _fn(name: str) -> str:
    start = JS.index(f"function {name}(")
    return JS[start : JS.index("\n  }\n", start)]


def test_showing_or_hiding_the_bar_never_moves_the_map() -> None:
    assert "Refit" not in _fn("gcSelectionChanged") and "gcRefitForSelection" not in JS
    assert '#graph-selection-dock"' in re.search(r"const GC_FIT_MENUS = [^;]*;", JS).group(0)


def test_the_bar_takes_the_keys_place_and_the_key_gives_way() -> None:
    rule = CSS[CSS.index(".dock.graph-selection-dock {") :][:600]
    key = CSS[CSS.index("\n.graph-legend-row {") :][:900]
    for line in ("left: var(--space-3);", "bottom: var(--space-3);"):
        assert line in rule and line in key
    assert re.search(r"\.graph-selecting \.graph-legend-row \{\s*visibility: hidden;", CSS)
    assert 'classList.toggle("graph-selecting", live.length > 0)' in _fn("gcSelectionChanged")


def test_the_bar_is_after_the_map_so_tab_reaches_it() -> None:
    assert HTML.index('id="graph-zoom"') < HTML.index('id="graph-selection-dock"')
