"""Back off the manual or Statistics onto the tab under it does not re-render that tab.

UI_MODERNISATION_PLAN, W34 gap5 (owner-asks-audit-1108 1620): a backdrop
click walked the router back and re-opened the Dashboard, one 580 ms frame,
of which `renderDashboard` was about 69 ms. Settings already skipped the
switch; the two overlays with history entries of their own (the manual and
Statistics, `OVERLAY_TABS`) did not: a probe on 2026-12-05 counted one
`switchTab` and one `renderDashboard` per Back off either.

Reads source text because: the guard is a branch inside `openHistoryEntry`,
and the behavioural check is the Playwright probe recorded in HISTORY.
"""

import re

from tests._app_js import all_js_text, app_js_text


def _open_history_entry() -> str:
    text = app_js_text()
    start = text.index("async function openHistoryEntry(")
    return text[start : text.index("\n}\n", start)]


def test_overlay_left_onto_its_own_tab_skips_switch_tab():
    body = _open_history_entry()
    guard = re.search(r"if \((?P<cond>[^\n]*entry\.tab === prefs\.get\(\"activeTab\"[^\n]*)\) return;", body)
    assert guard, "openHistoryEntry lost its early return for the tab already on screen"
    head = body[: guard.end()]
    over = re.search(r"const overOverlay = ([^\n]*);", head)
    assert over and "overOverlay" in guard["cond"], guard["cond"]
    assert '"settings"' in over[1] and "OVERLAY_TABS[from?.tab]" in over[1], over[1]
    assert guard.start() < body.index("await switchTab(entry.tab)")


def test_overlay_tabs_names_the_manual_and_statistics():
    text = all_js_text()
    assert re.search(r"const OVERLAY_TABS = \{ Manual: 1, Statistics: 1 \}", text)
