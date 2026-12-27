"""Source text: what the browser restyles is Chromium's to measure and pytest has no browser; the rule itself is run in node.

Each tab's page is built, drawn and laid out at idle before its first press, so the press only shows it (L-general-13000).

3,000 notes, 1440x900, 4x CPU, the first press on Notes: eight tasks over 50 ms before, four or fewer after, the page itself on
screen in the first frame where its outline used to be, and nothing in it moves after that. The figures are in the CHANGELOG line."""

from __future__ import annotations

import json
import re
import subprocess

from tests._app_js import JS_DIR, frontend_text
from tests.test_page_arrival_1222 import STAGE

CSS = JS_DIR.parent / "css"

SETUP = """
const pageArrives = { live: new Set(), box: (page, box) => (page.placed = box.width) }, built = [], calls = [];
const prefs = { get: () => "dashboard" };
Object.assign(window, { notesSidebarOwed: true });
const innerHeight = 900;
const heard = {};
const pages = {};
for (const name of ["dashboard", "notes", "library", "chat", "timeline", "graph"]) pages[`tab-${name}`] = new El(`tab-${name}`, null, name !== "dashboard");
for (const page of Object.values(pages)) {
  page.querySelectorAll = () => [];
  page.classList.add = (...all) => all.forEach((c) => page.set.add(c));
  page.classList.remove = (...all) => all.forEach((c) => page.set.delete(c));
}
pages["entry-list"] = Object.assign(new El("entry-list", null, false), { dataset: { stale: "1" } });
pages["library-grid"] = new El("library-grid", null, false);
const tabs = () => Object.values(pages).filter((p) => p.id.startsWith("tab-"));
const document = { hidden: false, addEventListener: (type, run) => (heard[type] = run), getElementById: (id) => pages[id],
  querySelector: (sel) => tabs().find((p) => !p.set.has("hidden") && (!sel.includes("page-ahead") || p.set.has("page-ahead"))),
  querySelectorAll: () => tabs().filter((p) => p.set.has("page-parked") && p.set.has("hidden")) };
const $ = (id) => pages[id];
const SURFACES = { whole: async (name, slot) => { built.push(name); await slot(); } };
let entriesComplete = true;
const lazyTabsReady = new Set(), listWindows = new Map();
const ensureModule = async () => true;
const drawSidebar = () => calls.push("sidebar");
const renderEntries = async () => { calls.push("list"); delete pages["entry-list"].dataset.stale; };
const renderNotesRail = { arrive: async () => calls.push("rail") };
const loadLibrary = async () => calls.push("library");
const state = (name) => [...pages[`tab-${name}`].set].sort().join(" ") + (pages[`tab-${name}`].dataset.arrived ? " +drawn" : "");
"""


def _run(body: str):
    ahead = (JS_DIR / "page-ahead.js").read_text(encoding="utf-8")
    code = ahead[ahead.index("pageArrives.ahead = (name)") : ahead.rindex("})();")]
    code += (JS_DIR / "page-park.js").read_text(encoding="utf-8")
    script = (
        STAGE
        + SETUP
        + code
        + "(async () => {const out = (x) => console.log(JSON.stringify(x));"
        + body
        + "})();"
    )
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_every_tab_page_waits_built_and_laid_out_and_the_notes_list_drawn():
    seen = _run("""
pageArrives.park.all(); await tick(20000);
out([built, calls, ["notes", "library", "chat", "timeline", "graph", "dashboard"].map(state), pages["tab-notes"].placed]);
""")
    parked = "hidden page-ahead page-parked"
    assert seen[0] == ["notes", "library", "chat", "timeline", "graph"]
    assert seen[1] == ["sidebar", "list", "rail"], (
        "the Library's code and data are not fetched in idle (L-general-154)"
    )
    assert seen[2] == [f"{parked} +drawn", parked, parked, parked, parked, ""]
    assert seen[3] == 100


def test_a_page_stands_unskipped_for_two_frames_so_its_bars_are_fitted_before_it_waits():
    """Skipped, its boxes report to no size observer: Notes' bar went from two rows to one after it showed (a 0.06 shift)."""
    seen = _run("""
const page = pages["tab-chat"]; page.set.add("page-ahead"); page.set.add("page-parked");
pageArrives.park.air(page); const during = state("chat"); await tick(2000); out([during, state("chat")]);
""")
    assert seen == ["hidden page-ahead", "hidden page-ahead page-parked"]


def test_the_press_lets_go_of_the_page_it_shows_and_of_no_other():
    seen = _run("""
pageArrives.park.all(); await tick(20000);
pages["tab-dashboard"].set.add("hidden"); pages["tab-notes"].set.delete("hidden"); pageArrives.ahead.end();
out([state("notes"), state("library")]);
""")
    assert seen == [" +drawn", "hidden page-ahead page-parked"]


def test_a_page_pressed_while_it_is_being_drawn_is_left_alone():
    seen = _run("""
const wait = later(3500);
pageArrives.park.draws.library = async () => { await wait; return true; };
pageArrives.park.one("library"); await tick(3000); pageArrives.park.near("library", pages["tab-library"]); await tick(300);
pages["tab-library"].set.delete("hidden"); pages["tab-dashboard"].set.add("hidden"); pageArrives.ahead.end();
await tick(5000); out(state("library"));
""")
    assert seen == ""


def test_the_library_is_drawn_once_the_pointer_or_the_focus_reaches_its_tab():
    seen = _run("""
pageArrives.park.all(); await tick(20000); calls.length = 0;
pageArrives.ahead("library"); heard.focusin({ target: { closest: () => ({ dataset: { tab: "library" } }) } }); await tick(5000);
out([calls, state("library")]);
""")
    assert seen == [["library"], "hidden page-ahead page-parked +drawn"]


def test_a_note_saved_elsewhere_draws_the_waiting_list_again():
    seen = _run("""
pageArrives.park.all(); await tick(20000); calls.length = 0;
pages["entry-list"].dataset.stale = "1"; pageArrives.park.owed(); await tick(5000);
const waiting = [...calls]; calls.length = 0;
pages["tab-notes"].set.delete("hidden"); pageArrives.ahead.end();
pages["entry-list"].dataset.stale = "1"; pageArrives.park.owed(); await tick(5000);
out([waiting, calls]);
""")
    assert seen == [["list", "rail"], []]


def test_a_waiting_page_is_skipped_by_the_browser_so_nothing_in_it_is_painted_focused_or_read_out():
    css = (CSS / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert re.search(r"\.page-parked\.hidden \{\s*content-visibility: hidden;\s*\}", css)
    assert "pageArrives.after(pageArrives.idle)" in frontend_text(
        "shell-reminders.js"
    ) and "pageArrives.park.all()" in frontend_text("page-ahead.js"), "nothing starts it"


def test_a_list_marked_stale_while_away_asks_for_its_draw():
    body = (
        frontend_text("notes-list-load.js")
        .split("function renderEntriesWhenShown(", 1)[1]
        .split("\n}\n", 1)[0]
    )
    assert (
        body.index('list.dataset.stale = "1"')
        < body.index("pageArrives.park?.owed()")
        < body.index("} else renderEntries(")
    )


def test_what_looks_for_a_control_on_screen_does_not_take_a_waiting_page_for_one():
    """A page waiting laid out has boxes, so `getClientRects` finds them; `checkVisibility` says no for what is skipped."""
    reveal, guide = frontend_text("reveal-targets.js"), frontend_text("help-chat.js")
    assert "document.querySelectorAll(sel)].filter((el) => el.checkVisibility())" in reveal
    assert "if (el && el.checkVisibility()) return resolve(el);" in reveal
    assert "if (el?.checkVisibility()) return el;" in guide
    assert '!$("tasks").checkVisibility()) return;' in frontend_text("tasks-view.js"), "n on the Dashboard made a task"
    assert '$("promises").checkVisibility()) load();' in frontend_text("promises-view.js")


#: Sheets that come with the page's idle start or a door of their own, not with a tab's first press (L-general-13200).
KEYFRAMES_LATER = {
    "atlas-lazy.css",
    "characters-lazy.css",
    "companion-doings-lazy.css",
    "companion-throw-lazy.css",
    "companion-travel-lazy.css",
    "diagram-lazy.css",
    "file-drop-lazy.css",
    "glass-bars-lazy.css",
    "meetings-lazy.css",
    "screensaver-lazy.css",
    "ui-reveal-lazy.css",
}


def test_a_page_s_lazy_sheet_brings_no_keyframes():
    """`@keyframes` arriving late restyles the whole document: 198 ms at 4x in the first press on the Library, 1,175 elements."""
    held = {p.name for p in CSS.glob("*-lazy.css") if re.search(r"@keyframes\s", p.read_text(encoding="utf-8"))}
    assert held <= KEYFRAMES_LATER, f"move the keyframes to 07-whiteboard-misc.css or characters-lazy.css: {sorted(held - KEYFRAMES_LATER)}"


def test_the_companion_following_the_pointer_restyles_its_eyes_not_its_whole_figure():
    """Two inherited numbers on the figure restyled all of it on each move, the press's own included: 262 elements, now about 40."""
    lazy = (CSS / "characters-lazy.css").read_text(encoding="utf-8")
    for name in ("--nm-lx", "--nm-ly"):
        assert re.search(
            rf'@property {name} \{{\s*syntax: "<number>";\s*inherits: false;\s*initial-value: 0;\s*\}}',
            lazy,
        )
        for sheet in CSS.glob("*.css"):
            assert not re.search(rf"(?m)^\s*{name}:", sheet.read_text(encoding="utf-8")), (
                f"{sheet.name} sets it by rule"
            )
    js = frontend_text("avatars-lines.js")
    assert 'for (const el of [face, ...face.querySelectorAll(".nm-eyes, .nm-body")])' in js
    assert (
        "el.style.getPropertyValue(name) === look[i] || el.style.setProperty(name, look[i])" in js
    )


def test_a_waiting_page_takes_no_key_and_loads_nothing():
    """Notes waiting on its Tasks view had boxes, so `n` on the Dashboard was "new task" (hub review)."""
    js = CSS.parent / "js"
    assert '!$("tasks").checkVisibility()' in (js / "tasks-view.js").read_text(encoding="utf-8")
    assert '$("promises").checkVisibility()' in (js / "promises-view.js").read_text(encoding="utf-8")
