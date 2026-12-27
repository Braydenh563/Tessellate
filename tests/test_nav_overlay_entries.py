"""The manual and Statistics are places in the nav history (INBOX 1335), and no
row of the history list is crushed when the list scrolls (the owner, 2026-10-19).

Measured in Chromium at 1440x900 (untracked sweeps, scratchpad is at its cap):
with 8 rows the list scrolls (clientHeight 382, scrollHeight 543) and the
current row was 32px with scrollHeight 42 (subtitle clipped) against 52.5px for
the others; with `.nav-history-menu > * { flex: none }` every row is 52.5px.
The manual and Statistics each add one entry (stack 4 to 5), the list names
them, Back closes them, Forward reopens Statistics, the X steps back off.
These are the shapes the suite can see.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"


def _read(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_the_manual_and_statistics_record_a_visit_when_they_open():
    assert 'recordTabVisit("Manual")' in _read("manual.js")
    assert 'recordTabVisit("Statistics")' in _read("statistics.js")


def test_overlay_entries_are_named_routed_and_restorable():
    nav = frontend_text("navigation.js")
    # An overlay entry is named by its tab: the history list reads "Manual".
    # Overlays close before the settings branch returns, so Back from the
    # manual to a Settings entry closes the manual.
    restore = nav[nav.index("async function openHistoryEntry") :]
    assert restore.index("window.overlayGo?.(entry)") < restore.index('entry.tab === "settings"')
    lazy = _read("router-overlays.js")
    assert "async function overlayGo(" in lazy
    assert 'entry.tab === "Manual"' in lazy and 'entry.tab === "Statistics"' in lazy


def test_closing_an_overlay_steps_back_unless_it_is_leaving_for_somewhere():
    assert "function overlayClosed(" in _read("router-overlays.js")
    assert 'overlayClosed("Manual"' in _read("manual.js")
    assert 'overlayClosed("Statistics"' in _read("statistics.js")
    assert "close?.({ stay: true })" in _read("manual.js")
    assert "close?.({ stay: true })" in _read("statistics.js")


def test_browser_back_does_not_swallow_the_overlay_step():
    assert "OVERLAY_TABS[tabHistory.stack[tabHistory.index]?.tab]" in _read("router-overlays.js")


def test_a_meeting_has_an_address_that_reads_both_ways():
    """A reload in the middle of a meeting dropped to the notes list, and Back from one opened somewhere else."""
    run = """
      const window = globalThis; Object.assign(window, { location: { hash: "" }, document: {}, addEventListener() {}, historyTitles: new Map([["meeting:7", "Sync"]]), tabHistory: { stack: [], index: 0 } });
    """ + _read("router.js") + """
      console.log(JSON.stringify([routeHash({ tab: "Meeting", section: "meeting:7" }), routeEntry("#/meetings/7"), routeEntry("#/meetings"), routeHashFor("meeting", 7), appAddressLabel("#/meetings/7")]));
    """
    out = subprocess.run(["node", "-e", run], capture_output=True, text=True, timeout=30, check=True).stdout
    assert json.loads(out) == ["#/meetings/7", {"tab": "Meeting", "section": "meeting:7"}, None, "#/meetings/7", "Sync"]


def test_history_rows_have_icons_for_the_overlays():
    assert 'Manual: "book-open-text"' in _read("nav-history.js")
    assert 'Statistics: "chart-bar"' in _read("nav-history.js")


def test_no_history_row_shrinks_when_the_list_scrolls():
    css = (ROOT / "frontend" / "css" / "nav-history-lazy.css").read_text(encoding="utf-8")
    assert ".nav-history-menu > * {\n  flex: none;\n}" in css


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_back_closes_a_dialog_that_a_sheet_host_draws_with_no_x_of_its_own():
    # Quick note, New goal, the template and stats dialogs: `headless` sheets with no `.sheet-close`.
    # Back pressed nothing, then took the step back, so it did nothing at all.
    source = _read("router-overlays.js")
    start = source.index("function routerCloseTopOverlay")
    end = source.index("\n}\n", start) + 3
    script = (
        #: `openSheet` puts its own closer on every sheet, a `<sheet-host>`'s and a headless page's too.
        "let closed=0;const sheet={id:'',dataset:{},classList:{contains:()=>false},querySelector:()=>null,closeSheet(){closed++;}};"
        "const document={querySelector:()=>null,getElementById:()=>null,querySelectorAll:(s)=>s.startsWith('.sheet')?[sheet]:[]};"
        + source[start:end]
        + "console.log(routerCloseTopOverlay(), closed);"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
    assert out == "true 1"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_back_leaves_a_meetings_page_to_the_history_and_closes_what_lies_over_it():
    source = _read("router-overlays.js")
    start = source.index("function routerCloseTopOverlay")
    end = source.index("\n}\n", start) + 3
    script = (
        "const closed=[];const made=(name)=>({id:'',dataset:{sheet:name},classList:{contains:()=>false},querySelector:()=>null,closeSheet(){closed.push(name);}});"
        "let sheets=[];const document={querySelector:()=>null,getElementById:()=>null,querySelectorAll:(s)=>s.startsWith('.sheet')?sheets:[]};"
        + source[start:end]
        + "routerCloseTopOverlay.place='Meeting';sheets=[made('meeting')];const alone=routerCloseTopOverlay();"
        "sheets=[made('meeting'),made('menu')];console.log(alone, routerCloseTopOverlay(), closed.join());"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
    assert out == "false true menu"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_back_answers_a_question_dialog_as_escape_does_and_keeps_the_page():
    source = _read("router-overlays.js")
    start = source.index("function routerCloseTopOverlay")
    end = source.index("\n}\n", start) + 3
    script = (
        "class KeyboardEvent{constructor(t,o){this.type=t;this.key=o.key;}}let got='';"
        "const ask={dispatchEvent:(e)=>{got=e.type+':'+e.key;}};"
        "const document={querySelector:()=>null,getElementById:()=>null,querySelectorAll:(s)=>s==='.confirm-overlay'?[ask]:[]};"
        + source[start:end]
        + "console.log(routerCloseTopOverlay(), got);"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout.strip()
    assert out == "true keydown:Escape"
