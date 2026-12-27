"""Source text: the CSS needs a layout engine and a tab switch a browser; the read itself runs in node.

The Reminders page is drawn when it can be seen (L-general-8553): a start with a reminder due drew 212 rows under the
dashboard, one frame of 229 ms on a Windows machine, and every reminder set from a note drew them again."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

NODE = shutil.which("node")
ROOT = Path(__file__).resolve().parent.parent


def _cut(text: str, head: str, end: str) -> str:
    start = text.index(head)
    return text[start : text.index(end, start) + len(end)]


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_change_made_elsewhere_reads_the_open_list_and_draws_nothing():
    shell = frontend_text("shell-reminders.js")
    load = _cut(shell, "async function loadReminders()", "\n}\n")
    helpers = _cut(frontend_text("reminder-edit.js"), "loadReminders.dropGone = ", "\n};\n")
    helpers += _cut(shell, "loadReminders.readOnly = ", "\n};\n") + _cut(shell, "loadReminders.unseen = ", ";\n")
    ran = subprocess.run([NODE, "-e", f"""
        let hidden = true, opensDuringTheRead = false;
        const drawn = [], reads = [], cleared = [];
        const rows = [1, 2, 3].map((id) => ({{ dataset: {{ id: String(id) }}, remove() {{ cleared.push(id); }} }}));
        const document = {{ getElementById: () => ({{ classList: {{ contains: () => hidden }} }}), querySelectorAll: () => rows }};
        const $ = () => null;
        const remindersDone = {{ token: 0, page: 50 }}, reminderCountsCache = new Map([[7, 2]]);
        let reminderFilter = "open";
        const openReminders = async (age) => {{ reads.push(age); if (opensDuringTheRead) hidden = false; return [{{ id: 1 }}, {{ id: 3 }}]; }};
        const showSkeletons = () => {{ drawn.push("page"); throw new Error("stop here"); }};
        {load}
        loadReminders.spelled = async () => "";
        {helpers}
        (async () => {{
          await loadReminders();
          const away = [drawn.length, reads.join(), cleared.join(), reminderCountsCache.size];
          opensDuringTheRead = true;
          await loadReminders().catch(() => {{}});
          console.log(JSON.stringify([away, drawn.length]));
        }})();
    """], capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0, ran.stderr
    away, opened = json.loads(ran.stdout)
    assert away == [0, "0", "2", 0], "one fresh read, the row that went is off the list, the counts are asked again, no draw"
    assert opened == 1, "a page opened while the read was out is drawn"


def test_what_looks_for_a_row_opens_the_page_first():
    assert 'await switchTab("reminders")' in _cut(frontend_text("capture-ask-more.js"), "async function flashReminder(", "\n}\n")


def test_the_rest_of_a_big_notebook_waits_for_the_page_on_its_way():
    """At 5,000 notes the four pages of a thousand shared the server with the dashboard's own reads: its digest took
    1,300 ms for 110 and the page was shown at its 1.5 s cap, at 1.9 s; now 0.8 s."""
    source = frontend_text("notes-list-load.js")
    load = _cut(source, "async function _loadEntries()", "\n}\n")
    assert load.index("if (!first) await notesListIdle(entriesEarly.lifted)") < load.index("superseded while it waited")
    idle = _cut(source, "const notesListIdle = ", "\n};\n")
    ran = subprocess.run([NODE, "-e", f"""
        let up; const window = {{}};
        const pageArrives = {{ live: new Set([1]), after: (go) => {{ if (pageArrives.live.size) up = go; else go(); }} }};
        {idle}
        (async () => {{
          let went = false;
          const waiting = notesListIdle(true).then(() => {{ went = true; }});
          await new Promise((go) => setTimeout(go, 20));
          const beside = went;
          up(); await waiting;
          pageArrives.live.clear(); up = null;
          await notesListIdle(true);
          console.log(JSON.stringify([beside, went, up]));
        }})();
    """], capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0, ran.stderr
    assert json.loads(ran.stdout) == [False, True, None], "held while a page is on its way, let go with it, and not held without one"


def test_a_reminder_off_screen_is_not_styled_and_its_tick_keeps_its_reach():
    """Source text: skipping needs a layout engine. At 4x CPU a return to a page of 217 reminders was a 545 and a 390 ms
    frame, 6,600 elements restyled; 154 and 84 with the rule. A skipping row clips presses to its box, so the tick's
    28 px were 24 until the box took its reach in."""
    css = (ROOT / "frontend" / "css" / "reminders-lazy.css").read_text(encoding="utf-8")
    rule = _cut(css, "#reminder-groups .entry-list > li:not(:focus-within) {", "}\n")
    assert "content-visibility: auto;" in rule and "contain-intrinsic-size: auto calc(" in rule, "without a size the scrollbar jumps"
    row = _cut(css, "  margin-inline: calc((1.25rem - var(--target-min)) / 2);\n", "}\n")  # what the tick is pulled out by
    assert "padding-inline: calc((var(--target-min) - 1.25rem) / 2);" in row


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_a_kept_list_is_numbered_once_and_a_row_gone_leaves_from_its_own_list():
    """Each row asked its list for its place, a scan of the whole list a row: 20 ms of a return to 217 reminders at 4x CPU."""
    source = frontend_text("row-window.js")
    start = source.index("windowRows.keyed = function keyed(")
    keyed = source[start : source.index("\n};\n", start) + 4]
    ran = subprocess.run([NODE, "-e", f"""
        let scans = 0;
        const clockOptions = {{ choice: () => "auto" }}, windowRows = {{}};
        const list = (group) => {{ const rows = []; return {{ dataset: {{ group }}, rows, get children() {{ scans++; return rows; }} }}; }};
        {keyed}
        const one = list("Overdue"), two = list("Later"), rows = windowRows.keyed();
        const box = {{ offsetParent: {{}}, dataset: {{}}, querySelector: () => null }};
        const draw = (ids) => {{
          rows.begin("open", box);
          return ids.map((id) => rows.row(id, "same", () => ({{ id, classList: {{ add() {{}}, remove() {{}} }} }})));
        }};
        const first = draw([...Array(50).keys()]);
        first.forEach((node, i) => {{ const ul = i < 30 ? one : two; node.parentNode = ul; ul.rows.push(node); }});
        rows.end(box);
        scans = 0;
        const again = draw([...Array(49).keys()]);
        const asked = scans, left = [];
        box.querySelector = (at) => {{ left.push(at); return null; }};
        rows.end(box);
        console.log(JSON.stringify([asked, again.every((node, i) => node === first[i]), left]));
    """], capture_output=True, text=True, timeout=30)
    assert ran.returncode == 0, ran.stderr
    assert json.loads(ran.stdout) == [2, True, ['ul[data-group="Later"]']]
