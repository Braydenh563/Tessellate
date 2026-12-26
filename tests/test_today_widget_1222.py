"""Source text: the page is not run under pytest, so the wiring is read; the ticks were driven in a browser. The Dashboard's Today widget (L-general-4727): what is due today, reminders and tasks in time order, each with its tick."""

import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text, day_words_js


def test_the_widget_is_offered_and_starts_off():
    dashboard = frontend_text("dashboard.js")
    assert re.search(r'\n  today: \{ title: "ph:[a-z-]+ Today".*due: true', dashboard)
    assert '"today"' in dashboard.split("const DASH_OPT_IN = ", 1)[1].split(";", 1)[0]


def test_it_reads_the_lists_the_two_pages_read_and_ticks_the_way_they_do():
    today = frontend_text("dash-today.js")
    assert "openReminders()" in today and 'apiJson("/note-tasks"' in today
    assert "renderRemindersWidget.check(li, row.reminder || row.task" in today and "loadReminders.tickTask(" in today
    assert "loadReminders.tickTask = (project, task, done) => send(" in frontend_text("tasks-view.js")


def test_an_undo_draws_both_due_lists_again():
    assert 'appState.subscribe("reminders"' in frontend_text("dashboard-cards.js").split("renderRemindersWidget.redraw = ", 1)[1][:900]
    assert "renderRemindersWidget.redraw?.()" in frontend_text("tasks-view.js")


def test_the_tick_stands_beside_the_words():
    from tests._css_paths import CSS_DIR

    css = (CSS_DIR / "01-forms-settings.css").read_text(encoding="utf-8")
    assert "display: flex" in css.split(".dash-list li:has(> :is(.dash-check, .date-ahead-mark)) {", 1)[1].split("}", 1)[0]


STUBS = """
const NOW = new Date(2031, 4, 7, 13, 0);
const RealDate = Date;
globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [NOW.getTime()])); } static now() { return NOW.getTime(); } };
const at = (day, hour) => new RealDate(2031, 4, day, hour).toISOString();
globalThis.clockOptions = () => ({ hour12: false });
__DAY_WORDS__
globalThis.parseServerTime = (iso) => new RealDate(iso);
globalThis.dashDueWords = () => "Yesterday, 09:00";
globalThis.openReminders = async () => [
  { id: 1, text: "late one", due_at: at(6, 9) }, { id: 2, text: "tonight", due_at: at(7, 20) }, { id: 3, text: "tomorrow", due_at: at(8, 0) },
  { id: 4, text: "book taxi", due_at: at(7, 15) },
];
const task = (text, more = {}) => ({ text, done: false, someday: false, children: [], ...more });
globalThis.apiJson = async () => ({ projects: [
  { entry_id: 9, title: "Trip", someday: false, tasks: [
    task("book taxi", { reminder_id: 4, due_at: at(7, 15) }), task("no day"), task("ticked", { done: true, due_day: "2031-05-07" }),
    task("parent", { children: [task("pack", { due_day: "2031-05-07" })] }), task("visa", { due_day: "2031-05-05" }), task("later", { due_day: "2031-05-08" })] },
  { entry_id: 10, title: "Parked", someday: true, tasks: [task("one day", { due_day: "2031-05-07" })] },
] });
globalThis.lazyScript = async () => false;
const drawn = [];
globalThis.dashActionRow = (ul, row) => { drawn.push(`${row.title} | ${row.meta}`); ul.lastElementChild = { querySelector: () => ({}), classList: { toggle: (_, on) => on && drawn.push("  late") } }; };
globalThis.renderInlineMarkdown = () => {};
globalThis.renderRemindersWidget = { check: () => {} };
globalThis.document = { createElement: () => ({}) };
globalThis.smallButton = (label) => label;
"""
STUBS = STUBS.replace("__DAY_WORDS__", day_words_js())


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_overdue_first_then_the_day_in_order_and_a_task_with_a_time_once():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "frontend/js/dash-today.js").read_text(encoding="utf-8")
    script = STUBS + source + "\nrenderRemindersWidget.today({ append() {} }).then(() => console.log(drawn.join('\\n')));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout.strip().splitlines()
    assert [line for line in out if line != "  late"] == [
        out[0], "late one | Yesterday, 09:00", "pack | Trip", "book taxi | 15:00", "tonight | 20:00"]
    assert out[0].startswith("visa | Due ") and out.count("  late") == 2
