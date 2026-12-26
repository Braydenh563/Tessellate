"""Source text: the list, the free time and the drop run in node; what draws them needs a browser and was measured there.

"To fit in", beside the Timeline calendar's Day view: what waits with no time, and the time each is given.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests import _js_scope
from tests._app_js import JS_DIR

node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _js(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


#: Thursday 14 January 2027, 10:10, held still.
WORLD = """
const RealDate = Date;
const NOW = new RealDate(2027, 0, 14, 10, 10).getTime();
globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [NOW])); } static now() { return NOW; } };
const pad = (n) => String(n).padStart(2, "0");
const iso = (day, h, m = 0) => new RealDate(`2027-01-${pad(day)}T${pad(h)}:${pad(m)}:00`).toISOString();
const told = [], sent = [], moved = [];
let reminders = [], projects = [];
Object.assign(globalThis, {
  window: globalThis,
  timelineBucketKey: (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`,
  timelineCalDate: (key) => new Date(`${key}T00:00:00`),
  timelineDayShift: (key, n) => { const d = new Date(`${key}T12:00:00`); d.setDate(d.getDate() + n); return timelineBucketKey(d); },
  parseServerTime: (s) => new Date(s),
  clockOptions: { day: (d) => timelineBucketKey(d) },
  TIMELINE_CAL_TIME: { format: (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}` },
  presetDate: { time: () => "09:00" },
  notePreviewText: (s) => s, reminderDueText: (d) => timelineBucketKey(new Date(d)),
  timelineCal: { rows: [], parts: { clock: () => true, reschedule: (row, at) => moved.push([row.id, at.toISOString()]) } },
  timelineBlocks: { refresh() {}, reveal() {} },
  appState: { subscribe() {} },
  openReminders: async () => reminders,
  apiJson: async (url, opts) => {
    if (url === "/note-tasks") return { projects };
    sent.push([url, JSON.parse(opts.body)]);
    return { id: 9 };
  },
  pushBinPairUndo: async () => ({ undo: async () => {} }),
  settleUndoFromToast() {}, voiceLine: (...a) => a.join(" "),
  toast: (m) => told.push(m), toastAction: (m) => told.push(m),
  smallButton: (label, title, act) => Object.assign(document.createElement("button"), { textContent: label, title, act }),
});
const element = (tag) => ({
  tag, children: [], dataset: {}, attrs: {}, classes: [], classList: { add() {}, toggle() {} },
  append(...c) { this.children.push(...c); }, setAttribute(k, v) { this.attrs[k] = v; }, addEventListener() {},
  querySelector(sel) { return all(this, sel.slice(1))[0]; }, querySelectorAll() { return []; }, remove() {}, removeAttribute() {},
  get childNodes() { return this.children; },
});
globalThis.document = { addEventListener() {}, createElement: element, querySelectorAll: () => [], activeElement: null };
const all = (el, cls) => (el.children || []).flatMap((c) => [...(c.className?.split?.(" ").includes(cls) ? [c] : []), ...all(c, cls)]);
const task = (text, more = {}) => ({ text, line: 1, done: false, priority: "none", due_day: null, reminder_id: null, children: [], ...more });
const names = (box) => all(box, "timeline-cal-fitname").map((n) => n.textContent);
"""


def _run(body: str):
    script = f"{WORLD}\n{_js('timeline-cal-fit.js')}\n(async () => {{ {body} }})().then((out) => process.stdout.write(JSON.stringify(out ?? null)));"
    env = {"TZ": "UTC", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/node22/bin"}
    done = subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True, env=env)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


THREE = """
projects = [{ entry_id: 5, title: "Trip", someday: false, tasks: [
  task("Pack"), task("Visa", { priority: "high", line: 2 }), task("Tickets", { due_day: "2027-01-14", line: 3 }), task("Refund", { due_day: "2027-01-11", line: 4 })] }];
reminders = [{ id: 1, text: "Call the vet", due_at: iso(13, 9), recurring: "none", done: false }];
"""


@node
def test_late_things_come_first_then_due_then_important_then_the_rest():
    assert _run(THREE + "await timelineFit.load(); return names(timelineFit.column('2027-01-14'));") == ["Call the vet", "Refund", "Tickets", "Visa", "Pack"]


@node
def test_what_is_not_waiting_is_left_out():
    body = """
    projects = [
      { entry_id: 5, title: "Trip", someday: false, tasks: [task("Done", { done: true }), task("Later", { someday: true }), task("Has one", { reminder_id: 3 }),
        task("Next week", { due_day: "2027-01-20" }), task("Milk"), task("Parent", { children: [task("Child")] }), task("bread ")] },
      { entry_id: 6, title: "Copy", someday: false, tasks: [task("milk ")] },
      { entry_id: 7, title: "One day", someday: true, tasks: [task("Sail")] }];
    reminders = [{ id: 1, text: "Bread", due_at: iso(15, 9), recurring: "none", done: false },
      { id: 2, text: "Water plants", due_at: iso(13, 9), recurring: "daily", done: false },
      { id: 3, text: "Dentist", due_at: iso(13, 9), end_at: iso(13, 10), recurring: "none", done: false }];
    await timelineFit.load(); return names(timelineFit.column('2027-01-14'));"""
    assert _run(body) == ["Milk", "Parent", "Child"], "said twice, repeating, over, some day and not yet due all stay out"


@node
def test_a_day_that_has_gone_and_a_day_with_nothing_waiting_keep_their_width():
    assert _run(THREE + "await timelineFit.load(); return [timelineFit.column('2027-01-13'), timelineFit.fold('2027-01-13')];") == [None, None]
    assert _run("await timelineFit.load(); return timelineFit.column('2027-01-14');") is None


@node
def test_plus_offers_the_next_free_half_hour_and_past_eleven_the_day_after():
    how = "await timelineFit.load(); return all(timelineFit.column(DAY), 'timeline-cal-fithow')[0].textContent;"
    booked = "reminders.push({ id: 2, text: 'Standup', due_at: iso(14, 10, 30), end_at: iso(14, 11, 40), recurring: 'none', done: false });"
    today = how.replace("DAY", "'2027-01-14'")
    assert "Press + for 10:30," in _run(THREE + today)
    assert "Press + for 12:00," in _run(THREE + booked + today), "a meeting to 11:40 takes the half hour it ends in"
    assert "Press + for 09:00," in _run(THREE + how.replace("DAY", "'2027-01-16'")), "a day to come starts at the usual hour"
    full = "reminders.push({ id: 2, text: 'Long day', due_at: iso(14, 8), end_at: iso(14, 23), recurring: 'none', done: false });"
    assert "Press + for 09:00 tomorrow," in _run(THREE + full + today)


@node
def test_a_drop_takes_the_free_half_of_its_hour_and_refuses_one_gone_by():
    drop = THREE + "await timelineFit.load(); timelineFit.column('2027-01-14');"
    key = "'fit:task:5:1', '2027-01-14'"
    url, body = _run(drop + f"await timelineFit.drop({key}, 15); return sent[0];")
    assert (url, body["due_at"], body["entry_id"], body["text"]) == ("/reminders", "2027-01-14T15:00:00.000Z", 5, "Pack")
    half = "reminders.push({ id: 2, text: 'Tea', due_at: iso(14, 15), recurring: 'none', done: false });"
    assert _run(half + THREE.replace("reminders = [", "reminders = [...reminders, ") + "await timelineFit.load(); timelineFit.column('2027-01-14');"
                f"await timelineFit.drop({key}, 15); return sent[0][1].due_at;") == "2027-01-14T15:30:00.000Z"
    assert _run(drop + f"await timelineFit.drop({key}, 10); return sent[0][1].due_at;") == "2027-01-14T10:30:00.000Z", "this hour, from now on"
    assert _run(drop + f"await timelineFit.drop({key}, 8); return [sent.length, told.length];") == [0, 1]
    assert _run(drop + f"await timelineFit.drop({key}, null); return sent[0][1].due_at;") == "2027-01-14T10:30:00.000Z"


@node
def test_a_phone_starts_with_a_few_and_an_evening_still_offers_today():
    assert _run(THREE + "await timelineFit.load(); return names(timelineFit.fold('2027-01-14'));") == ["Call the vet", "Refund", "Tickets"]
    evening = "reminders.push({ id: 2, text: 'Work', due_at: iso(14, 8), end_at: iso(14, 21, 20), recurring: 'none', done: false });"
    how = "await timelineFit.load(); return all(timelineFit.column('2027-01-14'), 'timeline-cal-fithow')[0].textContent;"
    assert "Press + for 21:30," in _run(THREE + evening + how), "half past nine is still today"


@node
def test_a_late_reminder_is_moved_not_made_again():
    body = THREE + "await timelineFit.load(); timelineFit.column('2027-01-14'); await timelineFit.drop('fit:reminder:1', '2027-01-14', 16); return [moved, sent];"
    assert _run(body) == [[[1, "2027-01-14T16:00:00.000Z"]], []]


def test_the_day_is_planned_from_reminders_and_from_the_command_list():
    assert 'timelineCalendarCall("timelineCalendarPlan", state.picked)' in _js("reminder-month.js")
    assert '"plan-today": {' in _js("reveal-targets.js")
    assert 'reveal: "plan-today"' in _js("app-features.js")


def test_the_hours_open_at_now_and_the_line_moves_only_while_it_is_there():
    blocks = _js_scope.unwrapped(_js("timeline-cal-blocks.js"))
    assert "if (key === timelineBucketKey(new Date(), \"day\")) box.prepend(nowLine(key));" in blocks, "first, so the blocks lie over it"
    assert "if (!line.isConnected) return;" in blocks
    assert "timelineBlocks.openAt(pane, TIMELINE_CAL_FIRST_HOUR)" in _js("timeline-calendar.js")


def test_the_feeds_own_landing_leaves_a_phones_calendar_alone():
    body = _js("timeline-scrubber.js").split("function timelineScrollToToday() {", 1)[1]
    assert body.index('=== "calendar") return null;') < body.index('$("timeline-feed")')


def test_a_reminder_or_meeting_in_a_list_says_its_time():
    clock = _js("timeline-rows.js").split("timelineRowElement.clock = ", 1)[1][:400]
    assert 'density === "full" || row.allDay || row.until' in clock
    assert "timelineRowElement.clock(row, density)" in _js("timeline.js")


@node
def test_a_day_left_open_past_midnight_offers_a_time_still_to_come():
    body = THREE + """await timelineFit.load(); const box = timelineFit.column("2027-01-14");
    globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [NOW + 864e5])); } static now() { return NOW + 864e5; } };
    all(box, "timeline-cal-fitadd");
    await timelineFit.drop("fit:task:5:1", "2027-01-14", null); return sent.at(-1)[1].due_at;"""
    assert _run(body) == "2027-01-15T10:30:00.000Z"


@node
def test_a_second_press_before_the_answer_makes_no_second_reminder():
    body = THREE + """await timelineFit.load(); const box = timelineFit.column('2027-01-14');
    const [, , , visa, pack] = all(box, 'timeline-cal-fitrow').map((li) => li.children[2]);
    await Promise.all([pack.act(), pack.act(), visa.act()]); return sent.map(([, one]) => one.text);"""
    assert _run(body) == ["Pack"]


@node
def test_a_task_gone_from_its_note_is_not_made_a_reminder():
    body = THREE + "await timelineFit.load(); timelineFit.column('2027-01-14'); projects = [];"
    assert _run(body + "await timelineFit.drop('fit:task:5:1', '2027-01-14', 15); return [sent, told];") == [[], ["That task is no longer open in its note."]]


@node
def test_an_event_begun_the_night_before_keeps_its_hours_and_a_late_drop_stays_in_its_hour():
    night = "reminders.push({ id: 2, text: 'Night train', due_at: iso(15, 22), end_at: iso(16, 11), recurring: 'none', done: false });"
    how = "await timelineFit.load(); return all(timelineFit.column('2027-01-16'), 'timeline-cal-fithow')[0].textContent;"
    assert "Press + for 11:00," in _run(THREE + night + how)
    half = "reminders.push({ id: 2, text: 'Tea', due_at: iso(14, 10, 30), recurring: 'none', done: false });"
    drop = "await timelineFit.load(); timelineFit.column('2027-01-14'); await timelineFit.drop('fit:task:5:1', '2027-01-14', 10); return sent[0][1].due_at;"
    assert _run(THREE + half + drop) == "2027-01-14T10:11:00.000Z"


def test_the_calendar_reads_the_list_with_a_day_and_hands_it_its_drops():
    calendar = _js("timeline-calendar.js")
    assert ".then((ok) => ok && timelineFit.load())" in calendar and "window.timelineFit?.renew()" in calendar
    assert "if (!row) return window.timelineFit?.drop(key, day, hour);" in calendar
    assert 'appState.subscribe("notes"' in _js("timeline-cal-fit.js"), "a note changed elsewhere"
