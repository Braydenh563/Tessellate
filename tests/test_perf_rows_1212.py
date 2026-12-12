"""Source text: the perf audit's listener, fetch and rebuild rows (L-general-497 to 521) live in lazy
board and surface files the boot text does not hold, so each test reads the file it guards."""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _body(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    nxt = re.search(r"\n  (?:async )?function \w+\(", text[start + 10 :])
    return text[start : start + 10 + nxt.start()] if nxt else text[start:]


def test_the_board_library_fetches_only_the_sets_it_shows():
    """L-general-497: a board opened with its Library side open fetched all 16 built-in sets."""
    lib = _js("whiteboard-library.js")
    load = _body(lib, "wbLoadLibrary")
    assert "wbLibWantSets(all)" in load
    assert 'filter((s) => s.key !== "icons" && !wbLibState.isOff(s.key));' not in load
    want = _body(lib, "wbLibWantSets")
    assert "wbLibFolds" in want and "favourite" in want and "libQuery" in want
    #: A search, and the swap picker, still see every set.
    assert "wbLoadLibrary({ all: true })" in _body(lib, "wbRenderLibrary")
    assert "wbLoadLibrary({ all: true })" in _js("whiteboard-library-more.js")


def test_a_board_item_is_not_given_its_own_listeners():
    """L-general-497, 507: five text-box and five menu listeners on each object (3,000 on 300)."""
    items = _js("whiteboard-items.js")
    assert "content.on(" not in _body(items, "wbBuildObjectText")
    assert "wbWireObjectText(canvas.node())" in _body(items, "renderWbObjects")
    menu = _body(_js("whiteboard-place.js"), "wbWireContextMenu")
    assert ".on(" not in menu and "_wbCtxWired" in menu


def test_a_warm_dashboard_visit_with_nothing_new_keeps_its_widgets():
    """L-general-504: every visit rebuilt the greeting, menus and every widget body (16 requests)."""
    text = _js("dashboard-widgets.js")
    start = text.index("async function renderDashboard(")
    render = text[start : text.index("\n}\n", start)]
    fresh = text[text.index("renderDashboard.fresh = () => {") :][:600]
    assert "renderDashboard.drawn" in fresh and "renderDashboard.seen(" in fresh and "60_000" in fresh
    #: Kept before anything is drawn: the greeting is the first thing a render redoes.
    assert render.index("if (refresh && renderDashboard.fresh()) return;") < render.index("renderDashboardGreeting()")
    assert render.count("renderDashboard.drawn = {") == 1
    assert 'addEventListener("notebook-written", () => { renderDashboard.drawn = null; })' in text


def test_a_lag_report_is_not_a_notebook_write():
    """L-general-504: POST /logs/lag fired `notebook-written`, emptying the read cache and redrawing the dashboard."""
    lag = _js("lag-watch.js")
    post = lag[lag.index('api("/logs/lag"') :][:200]
    assert "readOnly: true" in post
