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


def test_warm_library_skills_bookmarks_and_timeline_visits_keep_their_lists():
    """L-general-506: Library, Skills, Bookmarks and Timeline were asked again and rebuilt on every visit."""
    library = _js("library-doc-types.js")
    assert 'apiJson("/library", { cacheMs: 60_000 })' in library
    sync = _js("notes-sync.js")
    remote = sync[sync.index("if (!ids.length) return;") :][:400]
    assert "clearApiCache();" in remote and remote.index("clearApiCache();") < remote.index("refreshEntries(ids)")
    bars = _js("library-selectbars.js")
    assert '"library-view-skills": 60_000' in bars and '"library-view-links": 60_000' in bars
    keep = bars[bars.index("LIBRARY_SECTION_KEEP = {") :][:400]
    assert 'addEventListener("notebook-written"' in keep and "delete librarySectionShownAt[id]" in keep
    timeline = _js("timeline.js")
    opener = timeline[timeline.index("function openTimelineTab() {") :][:900]
    assert "timelineRenders.shown" in opener and "60_000" in opener and opener.index("return;") < opener.index("renderTimeline();")
    assert "timelineRenders.shown = { key, at: Date.now() };" in opener
    #: A failed read is not kept: the next visit asks again.
    assert timeline.count("timelineRenders.shown = null;") == 2


def test_boot_asks_goals_and_the_ask_count_once():
    """L-general-516: boot asked `/goals?kind=goal&state=open` and `/ask-history/stats` twice each."""
    from tests._app_js import app_js_text

    text = app_js_text() + _js("dashboard.js") + _js("dashboard-cards.js") + _js("capture-ask-more.js") + _js("first-run.js")
    goals = re.findall(r'apiJson\("/goals\?kind=goal&state=open"(, \{[^}]*\})?\)', text)
    assert goals and all("cacheMs" in (o or "") for o in goals), goals
    stats = re.findall(r'apiJson\("/ask-history/stats"(, \{[^}]*\})?\)', text)
    assert stats and all("cacheMs" in (o or "") for o in stats), stats
    #: Only the boot read of the badge shares; a re-read after an answer asks the server.
    assert "loadAskHistoryBadge(5000);" in text and "async function loadAskHistoryBadge(cacheMs = 0) {" in text


def test_a_note_card_files_its_handlers_with_the_list():
    """L-general-507, 509: a note row carried 15 listeners (32 with tags) and a search repaint added 865."""
    card = _js("entry-card.js")
    body = card[card.index("function entryItem(") : card.index("function noteReviewActions(")]
    assert ".addEventListener(" not in body and "wireLongPress(" not in body
    assert "rowHost(options.host || li);" in body
    assert 'rowOn(span, "click", onClick)' in card and 'rowOn(b, "click", onClick)' in card
    assert "window.smallButton(label, title, null, ghost)" in card
    #: The menu's arrow keys arrive with its rows, on first open.
    assert "wireMenuKeyboard(menu, opener), true)" in card
    for name, call in (("notes-list-late.js", "host: list })"), ("notes-list-view.js", "host: list })"), ("phone-gestures.js", "host: card })")):
        assert call in _js(name), name


def test_the_host_runs_handlers_from_the_target_out_and_stops_where_told():
    """The delegated run keeps the browser's order: inner first, and a stopPropagation ends it."""
    import subprocess

    card = _js("entry-card.js")
    block = card[card.index("  const rowHandlers = new WeakMap()") : card.index("  const chip = (text, cls, onClick")]
    script = r"""
const vm = require("node:vm");
const ctx = { added: [], wireLongPress: () => {} };
vm.createContext(ctx);
vm.runInContext(process.argv[1] + "\nthis.api = { rowOn, rowHost, rowRun };", ctx);
const { rowOn, rowHost, rowRun } = ctx.api;
const host = { addEventListener: (t) => ctx.added.push(t) };
const li = { parentNode: host }, chipEl = { parentNode: li }, inner = { parentNode: chipEl };
const seen = [];
rowOn(li, "click", () => seen.push("li"));
rowOn(chipEl, "click", () => seen.push("chip"));
rowOn(chipEl, "click", () => seen.push("chip2"));
rowHost(host); rowHost(host);
const ev = (target) => ({ target, type: "click", cancelBubble: false, stopImmediatePropagation() { this.stopped = true; }, stopPropagation() { this.cancelBubble = true; } });
rowRun(ev(inner), host);
const stopping = ev(chipEl);
rowOn(chipEl, "click", (e) => e.stopPropagation());
rowRun(stopping, host);
console.log(JSON.stringify({ seen, added: ctx.added.length, stopped: !!stopping.stopped }));
"""
    out = subprocess.run(["node", "-e", script, block], capture_output=True, text=True, check=True).stdout
    assert out.strip() == '{"seen":["chip","chip2","li","chip","chip2"],"added":6,"stopped":true}'
