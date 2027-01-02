"""WORLD_CLASS_PLAN D6: the calendar strip and the day pair in a daily note's head.

The backend (`/entries/daily`, `/entries/daily/{day}`) and Ctrl+D were built
first; what was left was the two surfaces this file holds in place. The suite
cannot open a browser, so the shapes that would silently break are pinned
statically and `scratchpad/ui-sweeps/daystrip.js` drives the real thing.
"""

from __future__ import annotations


import re
from pathlib import Path

from tests._app_js import frontend_text
from tests._app_js import index_html_text
from tests._guide import guide

ROOT = Path(__file__).resolve().parents[1]
HTML = index_html_text()
TIMELINE = frontend_text("timeline.js")


def _function(source: str, signature: str) -> str:
    start = source.index(signature)
    return source[start : source.index("\n}\n", start)]


def test_the_strip_lives_in_the_tab_not_in_the_dock():
    # Seven buttons in the dock would spend its whole seven-control ceiling.
    assert 'id="timeline-daystrip"' in HTML
    dock_start = HTML.index('data-dock-name="timeline"')
    dock_end = HTML.index('id="timeline-intro"', dock_start)
    assert 'id="timeline-daystrip"' not in HTML[dock_start:dock_end]


def test_a_press_never_writes_a_note():
    """The owner's rule for Start today's note ("it shouldnt make the note yet")
    holds for every day: opening or starting a day reads, and the composer is
    the only way a note comes into being."""
    for signature in ("async function openDayPage(", "function startDayNote(", "async function renderTimelineDayStrip("):
        body = _function(TIMELINE, signature)
        assert "POST" not in body, signature
        assert 'method:' not in body, signature
    assert 'showNotesSection("capture")' in _function(TIMELINE, "function startDayNote(")


def test_a_day_is_asked_about_before_it_is_read():
    """A day with no page is an answer, not a 404 in the console (errors.js
    counts those): `openDayPage` asks `GET /entries/daily` first."""
    body = _function(TIMELINE, "async function openDayPage(")
    assert body.index("/entries/daily?through=") < body.index("/entries/daily/${key}")


def test_the_strip_reads_the_endpoint_written_for_it():
    body = _function(TIMELINE, "async function renderTimelineDayStrip(")
    # One helper answers both the strip and the month popover.
    assert "timelineDayPages(first, end)" in body
    assert "/entries/daily?through=${end}&days=${span}" in _function(TIMELINE, "async function timelineDayPages(")
    assert "TIMELINE_STRIP_DAYS = 7" in TIMELINE
    # The window ends at the last day with something on it, today at the least (L-general-4722), and Today brings it home.
    assert '$("timeline-days-later").disabled = end >= last' in body
    assert "timelineStripEnd = null" in TIMELINE[TIMELINE.index('$("timeline-jump-today")') :]


def test_the_day_pair_is_offered_for_a_note_titled_with_its_date():
    cards = frontend_text("note-cards.js")
    assert re.search(r"\^\\d\{4\}-\\d\{2\}-\\d\{2\}\$/\.test\(entry\.title\)", cards)
    assert "dailyNotePair(entry.title)" in cards
    pair = _function(TIMELINE, "function dailyNotePair(")
    assert "openDayPage(other)" in pair
    # One day before, one day after.
    assert "side(-1" in pair and "side(1" in pair


def test_the_strip_has_its_styles_and_stays_flat():
    css = (ROOT / "frontend" / "css" / "06-timeline-dialogs.css").read_text(encoding="utf-8")
    assert "grid-template-columns: repeat(7, minmax(0, 1fr))" in css
    # Flat on the page: no card or glass around the strip (surface budget).
    assert not re.search(r'id="timeline-daystrip"[^>]*class="[^"]*(card|glass)', HTML)


def test_the_guide_and_the_timeline_help_name_the_strip():
    assert "the calendar strip shows the last seven days" in guide("timeline-controls")


def test_the_month_popover_is_the_popover_shell_with_a_roving_grid():
    """D6's overflow: the month label opens a calendar on the popover shell
    (`wireHelpPopover`), days after the last one with something on it are not offered, a picked day moves
    the strip and writes nothing, and the arrow keys walk the grid."""
    assert 'id="timeline-month-btn"' in HTML and 'aria-haspopup="dialog"' in HTML
    assert 'id="timeline-month-pop"' in HTML
    assert "wireHelpPopover(button, pop)" in TIMELINE
    day = _function(TIMELINE, "function renderTimelineMonthPop(")
    assert "button.disabled = key > timelineMonth.last()" in day
    assert "POST" not in day and "method:" not in day
    jump = _function(TIMELINE, "function timelineJumpToDay(")
    assert "openDayPage" not in jump and "closeHelpPopovers()" in jump
    keys = _function(TIMELINE, "function timelineMonthKeys(")
    for name in ("ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End", "PageUp", "PageDown", "Escape"):
        assert name in keys, name


def test_the_strip_is_one_header_with_the_arrows_by_the_month():
    """INBOX 543: the month sits between its arrows in one group, the days are
    one well spanning the row, and the seven are one Tab stop the arrow keys
    walk (the sweep measures the layout; this pins the shape)."""
    head = HTML[HTML.index('class="timeline-daystrip-head"') : HTML.index('id="timeline-daystrip-days"')]
    assert head.index('id="timeline-days-earlier"') < head.index('id="timeline-month-btn"') < head.index('id="timeline-days-later"')
    css = (ROOT / "frontend" / "css" / "06-timeline-dialogs.css").read_text(encoding="utf-8")
    days = css[css.index(".timeline-days {") : css.index("}", css.index(".timeline-days {"))]
    assert "background: var(--chip-bg)" in days and "max-width" not in days
    assert ".timeline-day.is-today .timeline-day-num" in css
    body = _function(TIMELINE, "async function renderTimelineDayStrip(")
    assert "button.tabIndex = key === stop ? 0 : -1" in body
    keys = _function(TIMELINE, "function timelineDayKeys(")
    for name in ("ArrowLeft", "ArrowRight", "Home", "End"):
        assert name in keys, name
    assert 'addEventListener("keydown", timelineDayKeys)' in TIMELINE


def test_the_strip_says_the_journal_streak():
    """L495 (D6's "a streak that counts days with a daily note"), reopened
    2026-11-14: decision 22 had only a session reason. The streak is a quiet
    line in the strip's head, not a dock control, asked over the endpoint's
    full window so a long run is not capped at the strip's seven days, and
    hidden under two days (one day is not a run)."""
    head = HTML[HTML.index('class="timeline-daystrip-head"') : HTML.index('id="timeline-daystrip-days"')]
    assert re.search(r'<span id="timeline-streak" class="[^"]*\bhidden\b[^"]*"', head)
    body = _function(TIMELINE, "async function renderTimelineDayStrip(")
    assert "/entries/daily?through=${today}&days=366" in body and "timelineStreakPaint(journal)" in body
    body = _function(TIMELINE, "function timelineStreakPaint(")
    assert 'nounCount(days, "day")} in a row' in body and "days >= 2" in body


def test_walking_the_strip_never_asks_the_streak_again():
    """Review 5907787263: every strip render asked for 366 days. The streak is
    kept per today and asked again only on a new day or a timeline load
    (`fresh`) or after a write (`notebook-written`, which every write that
    lands sends from `api`), run here in node against a counting `apiJson`."""
    import json
    import shutil
    import subprocess

    import pytest

    if not shutil.which("node"):
        pytest.skip("node is not installed")
    body = _function(TIMELINE, "async function renderTimelineDayStrip(")
    listen = 'document.addEventListener("notebook-written", () => {'
    saved = TIMELINE[TIMELINE.index(listen) : TIMELINE.index("});", TIMELINE.index(listen)) + 2]
    saved = saved.replace(listen, "(() => {") + "();"  # the listener's body, run as the save would
    keep = body[body.index("  if (fresh ||") : body.index("  }\n", body.index("  if (fresh ||")) + 4]
    script = """
const timelineRenders = { streak: null };
const timelineRecall = { day: "" }; // the same listener forgets the year menu's day
const asked = [];
function apiJson(url) { asked.push(url); return Promise.resolve({ streak: 3 }); }
function strip(today, fresh) {
""" + keep + """}
strip("2026-11-21", false);
strip("2026-11-21", false);
strip("2026-11-21", false);
const walked = asked.length;
strip("2026-11-21", true);
const loaded = asked.length;
strip("2026-11-22", false);
const day = asked.length;
strip("2026-11-22", false);
""" + saved + """
strip("2026-11-22", false);
strip("2026-11-22", false);
console.log(JSON.stringify({ walked, loaded, day, saved: asked.length }));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    #: Walk, save, walk: one more call, not one per step.
    assert json.loads(out.stdout) == {"walked": 1, "loaded": 2, "day": 3, "saved": 4}
    # Sent from the shared write path, so every note save reaches it (review of PR 222), not the composer alone.
    assert 'document.dispatchEvent(new CustomEvent("notebook-written"' in _function(frontend_text("app.js"), "async function api(")
    assert "tessellate:note-saved" not in frontend_text("capture-ask.js")
    assert "if (journal === null) timelineRenders.streak = null;" in body
    assert "renderTimelineDayStrip({ fresh: true })" in _function(TIMELINE, "async function renderTimeline(")


def test_the_month_picker_is_built_by_the_popover_shell_not_a_click_listener() -> None:
    # The owner 2026-11-22: "November 2026" opened an empty picker (no title, no days). menus.js's
    # shared capture listener stops the press before a listener on the trigger runs, so the grid is
    # built from `_beforeOpen` (measured: title "November 2026", 7 weekday names, 30 days; sweep
    # scratchpad/ui-sweeps/monthpop.js).
    wiring = TIMELINE[TIMELINE.index('const button = $("timeline-month-btn");') :][:1200]
    assert "pop._beforeOpen = () => renderTimelineMonthPop(" in wiring
    assert "pop._afterOpen = " in wiring
    assert "button.addEventListener(" not in wiring
    menus = frontend_text("menus.js")
    assert "panel._beforeOpen?.();" in menus


def test_on_a_phone_the_month_gives_up_its_caret_so_the_year_menu_stays_in_the_run():
    """Measured at 390 (phonechrome.js): arrow 44 + "November 2026" with its caret 156 +
    arrow 44 + "Any year" 102 + three 4px gaps is 358px in a 330px strip, so the year menu wrapped
    to a row of its own and the list began at y=385 of 844, past the 40% first-screen rule (338).
    Under 600 the label drops its caret and its fixed minimum, and keeps a small pad, which is
    130px for the longest month name; the month still opens its calendar and says so by
    `aria-haspopup`."""
    css = (ROOT / "frontend" / "css" / "06-timeline-dialogs.css").read_text(encoding="utf-8")
    at = css.index("@media (max-width: 599.98px) {\n  .timeline-daystrip {")
    block = css[at : css.index("\n}\n", at)]
    label = re.search(r"\.timeline-daystrip-label\.ghost\.small\s*\{([^}]*)\}", block)
    # The month takes what the arrows and the year menu leave, on two lines if its name is long: a width of its own put
    # the year menu on a row of its own in a wider font (skeletons.spec.js measures it drawn).
    assert label and "flex: 1 1 0" in label.group(1) and "white-space: normal" in label.group(1)
    caret = re.search(r"\.timeline-daystrip-label \.ph\s*\{([^}]*)\}", block)
    assert caret and "display: none" in caret.group(1)


def test_a_written_day_reads_its_note_into_the_list_before_it_flashes_it():
    """The dot says the server has the note; the list is the page's last read (daystrip.js, a fresh notebook: the card was
    not among the rendered rows, `flashEntry` found none and said "No such note." for a note that exists, 1440)."""
    body = _function(TIMELINE, "async function openDayPage(key)")
    flash = body.index("flashEntry(note.id)")
    refresh = body.find("refreshEntries([note.id])")
    assert 0 <= refresh < flash, "openDayPage must read a note the list does not hold before it flashes it"
    assert "allEntries.some" in body[:flash]
