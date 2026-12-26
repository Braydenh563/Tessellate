"""Source text: the menus and the help are words on the page, read here; the drawing itself runs under node.

The calendar, the tasks and the reminders on paper (L-general-4749).

A week to pin up or a list to take out had no way to paper: Ctrl+P opened Find anything and no menu had Print.
`print-lists.js` draws each as headings, lists or a month's grid for the documents' own print dialog. The drawing runs here
under node with a small stand-in for the page; the menus, the lazy file and the help are read.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text, date_words_js

ROOT = Path(__file__).resolve().parents[1]
SURFACES = ROOT / "frontend" / "surfaces"

PROBE = r"""
const fs = require("fs");
class El {
  constructor(tag) { this.tag = tag; this.className = ""; this.dataset = {}; this.kids = []; this.own = ""; }
  set textContent(v) { this.own = v; this.kids = []; }
  get textContent() { return this.own + this.kids.map((k) => (typeof k === "string" ? k : k.textContent)).join(""); }
  append(...k) { this.kids.push(...k.filter((x) => x !== "")); }
  setAttribute(k, v) { this[k] = v; }
  get children() { return this.kids.filter((k) => typeof k !== "string"); }
  all(tag) { return this.children.flatMap((k) => [...(k.tag === tag ? [k] : []), ...k.all(tag)]); }
}
const D = (key) => new Date(`${key}T00:00:00`);
const day = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
global.document = { createElement: (tag) => new El(tag) };
global.window = {};
global.timelineDayShift = (key, n) => { const d = D(key); d.setDate(d.getDate() + n); return day(d); };
global.timelineCalDate = D;
global.ensureModule = async () => true;
global.nounCount = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
global.parseServerTime = (v) => new Date(v);
global.reminderDueText = (d) => `at ${d.toISOString().slice(0, 16)}`;
global.toast = (words) => { said.push(words); };
const said = [];
const asked = [];
global.printDialog = (source) => { asked.push(source); };
const row = (title, clock, more = {}) => ({ title, clockWords: clock, ...more });
const dayOf = (items, dots = []) => ({ items, dots, rows: [...items, ...dots], page: null });
const period = (span, first, last) => ({
  span, first, last, more: false, holidays: { "2026-12-25": "Christmas Day" }, clock: (r) => r.clockWords || "",
  days: new Map([
    ["2026-12-22", dayOf([row("Dentist", "3:00 PM"), row("Paid rent", "5:00 PM", { done: true })], [row("A note"), row("b"), row("c"), row("d"), row("e"), row("f")])],
    ["2027-01-02", dayOf([row("Outside", "1:00 PM")])],
  ]),
});
global.paintTimelineCalendar = {};
global.reminderFilter = "open";
global.remindersDone = { q: "" };
global.openReminders = async () => [
  { text: "Post the parcel", due_at: "2026-12-22T09:00:00Z", location: "Post office", recurring: "weekly", repeat_words: "every Tuesday" },
  { text: "Ring Sam", due_at: "2026-12-23T09:00:00Z" },
];
global.loadReminders = { matches: (r, q) => r.text.toLowerCase().includes(q), group: (rows) => ({ Overdue: [], Today: [rows[0]], Upcoming: rows.slice(1), Done: [] }) };
global.$ = () => ({ value: "" });
global.clockOptions = () => ({});
(async () => {
  (0, eval)(fs.readFileSync(process.argv[2], "utf8"));
  const out = {};
  const last = async (run) => { await run(); const s = asked.at(-1); return { s, page: await s.live() }; };
  paintTimelineCalendar.paper = () => period("month", "2026-12-01", "2026-12-31");
  let { s, page } = await last(() => window.printList("calendar"));
  const cells = page.all("td");
  out.month = { start: s.start, title: s.facts().title, heads: page.all("th").length, rows: page.all("tr").length - 1, cells: cells.length, weeks: page.all("table")[0].dataset.weeks,
    d1: cells.findIndex((c) => c.textContent.startsWith("1")), day: cells.find((c) => c.textContent.includes("Dentist")).textContent, holiday: cells.some((c) => c.textContent.includes("Christmas Day")), outside: page.textContent.includes("Outside") };
  paintTimelineCalendar.paper = () => period("week", "2026-12-21", "2026-12-27");
  ({ s, page } = await last(() => window.printList("calendar")));
  out.week = { start: s.start || null, days: page.all("h2").length, items: page.all("li").map((li) => li.textContent), quiet: page.all("p").length };
  paintTimelineCalendar.paper = () => period("agenda", "2026-12-01", "2026-12-31");
  ({ page } = await last(() => window.printList("calendar")));
  out.agenda = page.all("td").length;
  ({ s, page } = await last(() => window.printList("tasks", "Tasks", [{ title: "Garden", tasks: [{ text: "Dig", done: false, facts: ["High", "Fri"], children: [{ text: "Find the spade", done: true, facts: [], children: [] }] }] }])));
  const boxes = page.all("input");
  out.tasks = { heading: s.heading, h2: page.all("h2").map((h) => h.textContent), li: page.all("li").map((li) => li.textContent), boxes: boxes.map((b) => [b.type, Boolean(b.checked)]), first: page.all("li").every((li) => li.kids[0].tag === "input") };
  const before = asked.length;
  await window.printList("tasks", "Tasks", []);
  out.none = { asked: asked.length - before, said };
  ({ page } = await last(() => window.printList("reminders")));
  out.reminders = { h2: page.all("h2").map((h) => h.textContent), li: page.all("li").map((li) => li.textContent) };
  console.log(JSON.stringify(out));
})();
"""


@pytest.fixture(scope="module")
def drawn(tmp_path_factory: pytest.TempPathFactory) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("needs node")
    probe = tmp_path_factory.mktemp("print-lists") / "probe.js"
    probe.write_text(date_words_js() + "global.dateWords = dateWords;\n" + PROBE, encoding="utf-8")
    run = subprocess.run([node, str(probe), str(ROOT / "frontend" / "js" / "print-lists.js")], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr[-800:]
    return json.loads(run.stdout)


def test_a_month_is_a_grid_with_what_each_day_holds(drawn):
    month = drawn["month"]
    assert (month["heads"], month["rows"], month["cells"], str(month["weeks"])) == (7, 5, 35, "5")
    #: 1 December 2026 is a Tuesday.
    assert month["d1"] == 1
    assert "3:00 PM Dentist" in month["day"] and "A note" in month["day"]
    #: A full day says how much it left out, never drops it in silence.
    assert "2 more" in month["day"]
    assert month["holiday"] and not month["outside"]
    assert month["start"] == {"orientation": "landscape"}


def test_a_week_is_a_list_with_every_day_in_it(drawn):
    week = drawn["week"]
    assert week["days"] == 7 and week["quiet"] == 6
    assert "3:00 PM Dentist" in week["items"] and "f" in week["items"]
    assert week["start"] is None


def test_a_phone_prints_the_same_grid(drawn):
    #: Its screen has room for a list only; the paper is the same size as anyone's.
    assert drawn["agenda"] == 35


def test_tasks_print_as_boxes_with_their_sub_tasks(drawn):
    tasks = drawn["tasks"]
    assert tasks["h2"] == ["Garden"] and tasks["heading"] == "Print tasks"
    assert tasks["boxes"] == [["checkbox", False], ["checkbox", True]] and tasks["first"]
    assert tasks["li"][0].startswith("Dig (High, Fri)") and tasks["li"][1] == "Find the spade"


def test_an_empty_list_says_so_and_opens_nothing(drawn):
    assert drawn["none"] == {"asked": 0, "said": ["There are no tasks here to print."]}


def test_reminders_print_by_when_they_are_due(drawn):
    out = drawn["reminders"]
    assert out["h2"] == ["Today", "Upcoming"]
    assert out["li"][0] == "Post the parcel (at 2026-12-22T09:00, every Tuesday, Post office)"


def test_each_menu_has_print_and_its_file_loads_on_the_press():
    assert 'id="timeline-print"' in (SURFACES / "timeline.html").read_text(encoding="utf-8")
    assert 'id="tasks-print"' in (SURFACES / "notes.html").read_text(encoding="utf-8")
    assert 'id="reminders-print"' in (SURFACES / "reminders.html").read_text(encoding="utf-8")
    entries = frontend_text("lazy-entries.js")
    assert 'printLists: ["printList"]' in entries
    for name in ("timeline-print", "tasks-print", "reminders-print"):
        assert f'"{name}": {{' in frontend_text("reveal-targets.js")
        assert f'reveal: "{name}"' in frontend_text("app-features.js")


def test_a_sheets_own_start_is_not_kept_for_the_next_document():
    dialog = frontend_text("print-dialog.js")
    assert "...source.start" in dialog and "printPages.save(keptOf(d, setup))" in dialog


def test_the_guide_answers_how_to_print_them():
    from tessellate.ai import help_chat

    for question in ("how do I print my calendar", "print my tasks", "can I print my to do list", "print my reminders"):
        assert help_chat.topics_for(question)[0]["id"] == "print-lists", question
