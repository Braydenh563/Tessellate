"""Source text: the wiring between two classic scripts (a call site, a lazy file list, a css rule) has no value to
run; the values themselves are run in node below. Quick add's chips can be set by hand (L-ui-modernisation-642).

What the plain-words box read (day, time, repeat, priority) is one chip per
field: the chip that says what was read is also where a wrong reading is put
right, so nothing is shown twice. `frontend/js/quickadd-edit.js` holds the
editor; quickadd.js only calls it. The values are checked in node against
canned readings; the look and the keys are the sweep's
(`scratchpad/ui-sweeps/quickaddedit.js`), against a running app.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests import _js_scope
from tests._things import in_context
from tests._app_js import lazy_modules_source

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"

NODE_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const ctx = { console, Date, Math, JSON, Number, String, Array, Set, Map, WeakMap, Promise, RegExp, Object,
  setTimeout: () => 0, clearTimeout, encodeURIComponent, $: () => null, document: {}, navigator: {},
  authToken: () => "", apiJson: () => Promise.reject(new Error("no server here")), onSurface: () => {} };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), ctx);
vm.runInContext(fs.readFileSync(process.argv[3], "utf8"), ctx);
const span = (text, kind, phrase, value) => {
  const start = text.indexOf(phrase);
  return { kind, text: phrase, start, end: start + phrase.length, value, read_as: phrase };
};
const run = (surface, text, spans, edits, extra = {}) => {
  const state = { surface, text, reading: { intent: extra.intent || "", spans, slots: extra.slots || {}, question: extra.question, band: extra.band },
    off: new Set(extra.off || []), on: new Set(), opts: {}, edits };
  const slots = ctx.qaSlotsOf(state);
  return { title: slots.title, date: slots.date, time: slots.time, seconds: slots.seconds, recurring: slots.recurring,
    priority: slots.priority, range: slots.range, due: slots.due ? slots.due.toISOString() : null,
    missing: ctx.qaMissing(state), kept: Object.keys(state.edits || {}).sort() };
};
const out = {};
let t = "dentist friday 9am";
const dentist = () => [span(t, "date", "friday", "2026-10-16"), span(t, "time", "9am", "09:00")];
out.plain = run("reminder", t, dentist(), undefined);
out.day = run("reminder", t, dentist(), { date: { value: "2026-10-17", was: "2026-10-16" } });
out.stale = run("reminder", t, dentist(), { date: { value: "2026-10-17", was: "2026-10-09" } });
out.repeat = run("reminder", t, dentist(), { recurring: { value: "weekly", was: null } });
out.urgent = run("reminder", t, dentist(), undefined, { intent: "reminder", slots: { text: "dentist", due_at: "2026-10-16T09:00", priority: "high" } });
out.calmer = run("reminder", t, dentist(), { priority: { value: "low", was: "high" } }, { intent: "reminder", slots: { text: "dentist", due_at: "2026-10-16T09:00", priority: "high" } });
t = "review budget friday";
out.answered = run("reminder", t, [span(t, "date", "friday", "2026-10-16")], { time: { value: "14:30", was: null } });
t = "water the plants every day at 8am";
out.once = run("reminder", t, [span(t, "recurrence", "every day at 8am", "FREQ=DAILY;BYHOUR=8;BYMINUTE=0")], { recurring: { value: "", was: "daily" } });
t = "check oven in 30 minutes";
out.moved = run("reminder", t, [span(t, "duration", "in 30 minutes", "PT30M")], { date: { value: "2026-10-20", was: null }, time: { value: "18:00", was: null } });
t = "garden yesterday";
out.window = run("timeline", t, [span(t, "date", "yesterday", "2026-10-13")], { date: { value: "2026-10-12", was: "2026-10-13" } });
//: Two days in one sentence (audit b2): the reading asks and gives no due_at, though its chips could make one.
t = "meeting on friday or saturday at 3pm";
const two = () => [span(t, "date", "friday", "2026-10-16"), span(t, "datetime", "saturday at 3pm", "2026-10-17T15:00")];
const asks = { intent: "reminder", question: "Which day?", band: "unsure", slots: { text: "meeting or", due_at: null } };
out.twoDays = run("reminder", t, two(), undefined, asks);
out.twoDaysTime = run("reminder", t, two(), { time: { value: "10:00", was: "15:00" } }, asks);
out.oneOff = run("reminder", t, two(), undefined, { ...asks, off: ["date:11:17"] });
out.dayByHand = run("reminder", t, two(), { date: { value: "2026-10-16", was: "2026-10-17" } }, asks);
t = "gym mon wed fri 6am";
out.confirm = run("reminder", t, [span(t, "recurrence", "mon wed fri 6am", "FREQ=WEEKLY;BYDAY=MO,WE,FR;BYHOUR=6;BYMINUTE=0")], undefined,
  { intent: "reminder", question: "Repeat this every week?", band: "unsure", slots: { text: "gym", due_at: "2026-10-16T06:00", recurring: "FREQ=WEEKLY;BYDAY=MO,WE,FR" } });
t = "pay rent on the 15th of every month";
out.noTime = run("reminder", t, [span(t, "recurrence", "on the 15th of every month", "FREQ=MONTHLY;BYMONTHDAY=15")], undefined,
  { intent: "reminder", band: "sure", slots: { text: "pay rent", due_at: "2026-10-15T09:00", recurring: "monthly" } });
process.stdout.write(JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def edited(tmp_path_factory):
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    script = tmp_path_factory.mktemp("qaedit") / "harness.js"
    script.write_text(in_context(NODE_HARNESS), encoding="utf-8")
    run = subprocess.run(
        [node, str(script), str(_js_scope.unwrapped_copy(JS / "quickadd.js")), str(_js_scope.unwrapped_copy(JS / "quickadd-edit.js"))],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
        env={"TZ": "UTC", "PATH": ""},
    )
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


def test_a_day_set_by_hand_wins_and_the_read_time_stays(edited):
    assert edited["plain"]["due"] == "2026-10-16T09:00:00.000Z"
    assert edited["plain"]["priority"] == "normal"
    assert edited["day"]["date"] == "2026-10-17" and edited["day"]["time"] == "09:00"
    assert edited["day"]["due"] == "2026-10-17T09:00:00.000Z"
    assert edited["day"]["title"] == "dentist"


def test_a_hand_set_value_goes_when_the_words_read_differently(edited):
    """The edit was made against "friday the 9th"; the words now say the 16th,
    so the words win again and the edit is forgotten, not kept for later."""
    assert edited["stale"]["date"] == "2026-10-16"
    assert edited["stale"]["kept"] == []


def test_two_days_are_asked_about_until_one_is_chosen(edited):
    for held in ("twoDays", "twoDaysTime"):
        assert (edited[held]["due"], edited[held]["missing"]) == (None, "Which day?"), held
    assert (edited["oneOff"]["due"], edited["oneOff"]["missing"]) == ("2026-10-17T15:00:00.000Z", "")
    assert (edited["dayByHand"]["due"], edited["dayByHand"]["missing"]) == ("2026-10-16T15:00:00.000Z", "")


def test_a_list_of_days_is_confirmed_as_a_repeat_and_kept_whole(edited):
    confirm = edited["confirm"]
    assert (confirm["due"], confirm["recurring"]) == ("2026-10-16T06:00:00.000Z", "FREQ=WEEKLY;BYDAY=MO,WE,FR")
    assert confirm["missing"] == "Repeat this every week?"


def test_a_repeat_with_no_time_asks_nothing_and_takes_the_usual_hour(edited):
    none = edited["noTime"]
    assert (none["due"], none["recurring"], none["title"]) == (None, "monthly", "pay rent")
    assert none["missing"] == ""


def test_a_question_is_about_the_words_in_the_box_now():
    #: Audit b2: "What time on Fri, Dec 25?" stood under a new phrase that said 5 January.
    listen = (JS / "quickadd.js").read_text(encoding="utf-8").split('field.addEventListener("input", ')[1].split("\n")[0]
    assert 'state.answered = false; qaSetAsk(state, "");' in listen


def test_a_missing_time_is_answered_on_its_chip(edited):
    assert edited["answered"]["due"] == "2026-10-16T14:30:00.000Z"
    assert edited["answered"]["missing"] == ""


def test_repeat_and_priority_are_fields_too(edited):
    assert edited["repeat"]["recurring"] == "weekly"
    assert edited["once"]["recurring"] is None and edited["once"]["time"] == "08:00"
    #: What the reading said of the priority is saved, where it was dropped before.
    assert edited["urgent"]["priority"] == "high"
    assert edited["calmer"]["priority"] == "low"


def test_a_time_from_now_becomes_the_day_and_time_set(edited):
    assert edited["moved"]["seconds"] is None
    assert edited["moved"]["due"] == "2026-10-20T18:00:00.000Z"


def test_the_timeline_window_follows_an_edited_day(edited):
    assert edited["window"]["range"] == {"start": "2026-10-12", "end": "2026-10-12"}


def test_the_editor_is_its_own_lazy_file_called_from_quick_add():
    app = _js_scope.unwrapped((JS / "app.js").read_text(encoding="utf-8"))
    # shell-reminders-late.js joined the bundle ahead of its callers (71d66b66, boot diet).
    assert 'quickAdd: ["/css/quickadd-lazy.css", "/js/shell-reminders-late.js", "/js/quickadd-lines.js", "/js/quickadd.js", "/js/quickadd-edit.js"]' in lazy_modules_source()
    index = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert "quickadd-edit.js" not in index
    quick = (JS / "quickadd.js").read_text(encoding="utf-8")
    assert "quickAddAttach.edit?.draw(state, spans, qaDraw, qaSlotsOf)" in quick
    assert "quickAddAttach.edit?.apply(state, slots)" in quick
    #: Both saves that post a reminder carry the chip's priority.
    assert quick.count('priority: slots.priority || "normal"') == 2
    edit = (JS / "quickadd-edit.js").read_text(encoding="utf-8")
    assert "quickAddAttach.edit = " in edit
    #: One chip per field: the editor never builds a second row of controls.
    assert "qa-chips" not in edit


def test_one_chip_per_field_never_a_day_shown_twice():
    """The row's own cause (ui8's build drew four controls beside the read
    chips): a field with a read chip gets its editor on that chip, and only a
    field with no chip gets an add chip."""
    edit = _js_scope.unwrapped((JS / "quickadd-edit.js").read_text(encoding="utf-8"))
    body = edit.split("function qaEditDraw(")[1].split("\n}\n")[0]
    assert "shown.has(field)" in body
    css = (ROOT / "frontend" / "css" / "quickadd-lazy.css").read_text(encoding="utf-8")
    assert ".qa-chip-edit" in css and ".qa-chip-add" in css
