"""App-shell audit 1028 fixes (S1, S4 to S10): source-level guards.

The behaviour was measured in the running app (see the commit messages); these
keep the wiring from being removed.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import app_js_text, frontend_text
from tests._js_run import function, run

ROOT = Path(__file__).resolve().parent.parent


def test_flash_entry_renders_through_the_target():
    js = app_js_text()
    assert "jumpId: null" in js
    assert "noteEngine.jumpId = id;" in js
    assert "No such note." in js


def test_lock_screen_is_a_dialog_that_takes_focus():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    card = html[html.index('id="lock-card"') - 40 : html.index('id="lock-card"') + 120]
    assert 'role="dialog"' in card and 'aria-modal="true"' in card
    assert 'aria-labelledby="lock-title"' in card
    js = app_js_text()
    assert "lockReturn ||= document.activeElement;" in js
    assert "lockReturn = (lockReturn === document.body ?" in js and ")?.focus(); // a fresh load" in js


def test_ask_controls_wrap_on_a_phone():
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    rule = css[css.index("\n.ask-controls {") :].split("}", 1)[0]
    assert "flex-wrap: wrap;" in rule


def _node(script: str) -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    #: The plural helpers the shipped code calls: prefs.js is loaded before everything, status-late.js with the import.
    helper = ""
    for file, name in (("prefs.js", "nounCount"), ("status-late.js", "notesAndBoards")):
        source = (ROOT / "frontend" / "js" / file).read_text(encoding="utf-8")
        helper += source[source.index(f"function {name}(") :].split("\n}\n", 1)[0] + "\n}\n"
    done = subprocess.run([node, "-e", helper + script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def _extract(path: str, *heads: str) -> str:
    source = frontend_text(path)
    out = []
    for head in heads:
        start = source.index(head)
        out.append(source[start : source.index("\n}\n", start) + 3])
    return "\n".join(out)


def test_timeline_count_line_pluralises_and_marks_a_page():
    body = _extract("timeline.js", "function timelineUnitText(", "function timelineKindsText(", "function timelineCountLine(")
    script = (
        "let timelineNextCursor = null;\nconst timelineRenders = { total: null };\nconst timelineQuery = { words: () => '' };\n"
        + body
        + """
const out = [];
out.push(timelineCountLine(1, 1, timelineUnitText(1, "day")));
out.push(timelineCountLine(3, 3, timelineUnitText(2, "day")));
out.push(timelineCountLine(2, 7, timelineUnitText(1, "week")));
timelineNextCursor = "more";
out.push(timelineCountLine(100, 100, timelineUnitText(4, "month")));
out.push(timelineCountLine(1, 1, timelineUnitText(1, "year")));
timelineRenders.total = 1200;
out.push(timelineCountLine(100, 100, timelineUnitText(4, "month")));
out.push(timelineCountLine(2, 100, timelineUnitText(4, "month")));
timelineNextCursor = null;
out.push(timelineCountLine(3, 3, timelineUnitText(2, "day")));
console.log(JSON.stringify(out));
"""
    )
    assert json.loads(_node(script)) == [
        "1 item · 1 day",
        "3 items · 2 days",
        "2 of 7 items · 1 week",
        "100+ items · 4 months",
        "1+ items · 1 year",
        # The months of a part say nothing of the range's, and growing they moved the search (L-general-4809).
        # And the range's own count, not how much of it is read: "100 of 1200" read as a filter left on (blind test, 2026-12-27).
        # A thousand and more is written with its comma, as the Library writes it (2026-12-27).
        "1,200 items",
        "2 of 100 items (1,200 in the range)",
        "3 items · 2 days",
    ]


def test_theme_change_keeps_a_background_scheme():
    js = (ROOT / "frontend" / "js" / "settings.js").read_text(encoding="utf-8")
    body = js[js.index("function applyThemeChoice(") :].split("\n}\n", 1)[0]
    assert 'if (remember && !prefs.get("page-bg-dark", null)) {' in body


def test_import_summary_says_made_skipped_and_failed():
    body = _extract("settings-data.js", "function importSummary(")
    script = (
        body
        + """
console.log(JSON.stringify([
  importSummary({ imported: 5, ids: [1, 2, 3, 4, 5] }),
  importSummary({ imported: 1, already: 2, skipped: ["a.md: empty"] }),
  importSummary({ imported: 0, already: 3, skipped: [] }),
  importSummary({ ids: [7], skipped: ["x", "y"] }),
  importSummary({ imported: 0, skipped: ["bad.md: empty"] }),
]));
"""
    )
    assert json.loads(_node(script)) == [
        "Imported 5 notes.",
        "Imported 1 note, skipped 2 already here, 1 empty file left out.",
        "Imported 0 notes, skipped 3 already here.",
        "Imported 1 note, 2 failed.",
        "Imported 0 notes, 1 empty file left out.",
    ]


def test_an_import_that_made_nothing_still_says_what_happened():
    js = frontend_text("settings-data.js")
    body = js[js.index("function undoImport(") :].split("\n}\n", 1)[0]
    assert body.index("toast(importSummary(result))") < body.index("offerUndo(")


def test_palette_is_a_combobox_with_a_live_count():
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    start = html.index('<input type="search" id="finder-input"')
    field = html[start : html.index(">", html.index("spellcheck", start))]
    for attr in ('data-suggest-pane="finder-results"', 'aria-label="Find anything"'):
        assert attr in field
    assert re.search(r'id="finder-summary"[^>]*role="status"|role="status"[^>]*id="finder-summary"', html)
    js = (ROOT / "frontend" / "js" / "find-box.js").read_text(encoding="utf-8")
    assert "aria-activedescendant" in js and "if (summary.textContent !== line)" in js


def test_onboarding_dialog_is_named_by_its_slide_heading():
    """Onboarding dialog is named by its slide heading: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    tag = html[html.index('id="onboarding-overlay"') :].split(">", 1)[0]
    assert 'aria-labelledby="onboarding-title"' in tag and "aria-label=" not in tag


def test_unlock_focuses_the_open_tab_and_the_more_button_names_its_sheet():
    """L-general-655: focus is not BODY after unlock; #phone-more-btn has aria-controls."""
    html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'id="phone-more-btn" class="phone-tab-more"\n      aria-haspopup="dialog" aria-controls="sheet-more"' in html
    wiring = (ROOT / "frontend" / "js" / "settings-wiring.js").read_text(encoding="utf-8")
    assert '[role="tab"][aria-selected="true"]' in wiring and "L-general-655" in wiring
    assert "overlay.id = `sheet-${name}`" in (ROOT / "frontend" / "js" / "phone-shell.js").read_text(encoding="utf-8")


def test_completing_a_reminder_gives_an_undo_toast():
    """L-general-659: the checkbox's complete says so with Undo, like snooze and delete. The box is ticked here and Undo pressed."""
    source = "\n".join([function("reminder-edit.js", "reminderPutUndoably"), function("reminder-edit.js", "loadReminders.ticked"),
                        function("status.js", "offerUndo")])
    seen = run(source, """
    const puts = [], toasts = [];
    const apiJson = async (url, init) => puts.push([url, JSON.parse(init.body)]);
    const loadReminders = async () => {};
    const pushUndo = (label, undo, redo) => ({ label, undo, redo }), settleUndoFromToast = () => {};
    const toast = (text) => toasts.push([text]), toastAction = (text, label, press) => toasts.push([text, label, press]);
    const voiceLine = (kind, words) => words, atlasOn = () => {};
    """, """
    await loadReminders.ticked({ id: 4, done: false, recurring: "none" }, { checked: true });
    const said = toasts.map(([text, label]) => [text, label]);
    await toasts[0][2]();
    return [said, puts];
    """)
    assert seen[0] == [["Reminder done", "Undo"]]
    assert seen[1] == [["/reminders/4", {"done": True}], ["/reminders/4", {"done": False, "restore": True}]]


def test_the_calendar_add_sheet_returns_focus_to_its_day_cell():
    """L-general-658: Esc after `n` lands on the day cell, not BODY."""
    js = (ROOT / "frontend" / "js" / "timeline-cal-add.js").read_text(encoding="utf-8")
    assert "L-general-658" in js and ".timeline-cal-stop[data-cal-day=" in js


def test_the_notes_only_export_caveat_names_goals_and_lists():
    """L-general-661: Export JSON and CSV say goals and lists are not in them."""
    html = (ROOT / "frontend" / "surfaces" / "settings.html").read_text(encoding="utf-8")
    for button in ("export-json", "export-csv"):
        tag = html[html.index(f'id="{button}"') : html.index(f'id="{button}"') + 260]
        assert "goals, lists" in tag


def test_a_reload_does_not_reopen_settings():
    """L-general-663: a reload starts the view over; a pasted #/settings still opens."""
    js = (ROOT / "frontend" / "js" / "router.js").read_text(encoding="utf-8")
    assert 'entry.tab === "settings" && performance.getEntriesByType?.("navigation")?.[0]?.type === "reload"' in js
