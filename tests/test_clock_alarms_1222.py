"""The Clock's redesign (the owner, 2026-12-22: "these buttons being really thin
is wierd with how they are layed out ... the timer, stopwatch and alarms need a
good ui/ux redesign"): an alarm has days, a switch, snooze and dismiss on top of
the reminder that rings it; a finished timer stays until dismissed; laps are
numbered with the fastest and slowest named. The rules run in node on a fixed
clock (`_run`, tests/test_clock_panel_1551.py); the reminders API is a stub."""

from __future__ import annotations

from tests._app_js import frontend_text
from tests.test_clock_panel_1551 import _run, needs_node

#: 2023-11-14 22:13:20 UTC, a Tuesday.
NOW = 1_700_000_000_000

#: A reminders store behind `apiJson`, `openReminders` and `addReminder`, and the calls made.
API = r"""
const calls = [], rows = new Map(), binned = new Map();
let nextId = 1;
const fail = (status) => Object.assign(new Error(String(status)), { status });
sandbox.activeSpaceId = () => 1;
sandbox.loadReminders = () => {};
sandbox.presetDate = { snooze: () => 10 };
sandbox.offerUndo = (label, message, undo) => (sandbox.undo = undo);
sandbox.addReminder = async (text, local, note, extra) => {
  const r = { id: nextId++, text, due_at: new Date(local).toISOString(), recurring: extra.recurring, done: false };
  rows.set(r.id, r); calls.push(["POST", r.id]); return r;
};
sandbox.apiJson = async (path, opts) => {
  const id = Number(path.split("/")[2]);
  calls.push([opts.method, path, opts.body ? JSON.parse(opts.body) : null]);
  if (path.endsWith("/restore")) { rows.set(id, binned.get(id)); binned.delete(id); return rows.get(id); }
  if (!rows.has(id)) throw fail(binned.has(id) ? 409 : 404);
  if (opts.method === "DELETE") { binned.set(id, rows.get(id)); rows.delete(id); return {}; }
  Object.assign(rows.get(id), JSON.parse(opts.body)); return rows.get(id);
};
sandbox.openReminders = async () => [...rows.values()].filter((r) => !r.done).map((r) => ({ ...r }));
const alarms = () => JSON.parse(store.get("utility-alarms") || "[]");
const A = () => run("utilityOps.alarm");
"""


def _api(body: str, stored: dict | None = None):
    return _run(API + "(async () => {" + body + "})();", stored=stored, now=NOW)


@needs_node
def test_the_next_ring_is_the_next_allowed_day_at_that_time():
    got = _run(
        "const at = (t, d) => run(`utilityOps.alarm.next(${JSON.stringify(t)}, ${JSON.stringify(d)})?.toISOString() ?? null`);"
        "out({later: at('23:30', []), passed: at('07:05', []), now: at('22:13', []), monday: at('07:00', [1]), tonight: at('23:00', [2]), none: at('', [])});",
        now=NOW,
    )
    assert got["later"] == "2023-11-14T23:30:00.000Z" and got["passed"] == "2023-11-15T07:05:00.000Z"
    assert got["now"] == "2023-11-15T22:13:00.000Z", "a minute that has begun is passed"
    assert got["monday"] == "2023-11-20T07:00:00.000Z" and got["tonight"] == "2023-11-14T23:00:00.000Z"
    assert got["none"] is None


@needs_node
def test_days_go_to_a_repeat_rule_and_back_and_read_as_words():
    got = _run(
        "const r = (d) => run(`utilityOps.alarm.repeat(${JSON.stringify(d)})`);"
        "const w = (d) => run(`utilityOps.alarm.daysWords(${JSON.stringify(d)})`);"
        "const back = (s) => run(`utilityOps.alarm.daysOf(${JSON.stringify(s)}, new Date())`);"
        "out({once: r([]), all: r([0,1,2,3,4,5,6]), some: r([0, 5, 1]), words: [w([]), w([1,2,3,4,5]), w([6,0]), w([0,1,2,3,4,5,6]), w([0,3])],"
        " back: [back('none'), back('daily'), back('weekly'), back('FREQ=WEEKLY;BYDAY=MO,FR'), back('FREQ=MONTHLY')]});",
        now=NOW,
    )
    assert got["once"] == "none" and got["all"] == "daily" and got["some"] == "FREQ=WEEKLY;BYDAY=MO,FR,SU"
    assert got["words"] == ["Once", "Weekdays", "Weekends", "Every day", "Wed, Sun"]
    assert got["back"] == [[], [0, 1, 2, 3, 4, 5, 6], [2], [1, 5], None]


@needs_node
def test_the_next_ring_is_said_in_words():
    got = _run(
        "const w = (t) => run(`utilityOps.alarm.when(new Date(${JSON.stringify(t)}))`);"
        "out({a: w('2023-11-14T23:30:00Z'), b: w('2023-11-15T07:00:00Z'), c: w('2023-11-18T07:00:00Z'),"
        f" s: run(`utilityOps.alarm.when(new Date('2023-11-14T23:30:00Z'), {NOW}, true)`)}});",
        now=NOW,
    )
    assert got["a"].startswith("today at ") and got["a"].endswith("in 1 h 17 min")
    assert got["b"].startswith("tomorrow at ") and got["b"].endswith("in 8 h 47 min")
    assert got["c"].startswith("Saturday at ") and got["c"].endswith("in 3 d 8 h")
    #: Under a row's large time the time is not said twice.
    assert got["s"] == "Today, in 1 h 17 min"


@needs_node
def test_a_set_alarm_is_a_reminder_with_its_days_and_a_row():
    got = _api(
        "await A().set('07:30', 'Run', [1, 3]); await A().set('06:00', '', []);"
        "out({rows: alarms(), made: [...rows.values()]});"
    )
    assert [r["time"] for r in got["rows"]] == ["06:00", "07:30"], "sorted by time"
    assert got["rows"][1] == {"space": "1", "id": 1, "time": "07:30", "days": [1, 3], "label": "Run", "on": True}
    assert got["made"][0]["recurring"] == "FREQ=WEEKLY;BYDAY=MO,WE" and got["made"][0]["due_at"] == "2023-11-15T07:30:00.000Z"
    assert got["made"][1]["text"] == "Alarm" and got["made"][1]["recurring"] == "none"


@needs_node
def test_the_switch_stops_the_reminder_and_sets_it_again():
    got = _api(
        "await A().set('07:30', 'Run', [1]); await A().turn(alarms()[0], false);"
        "const off = { row: alarms()[0], reminder: { ...rows.get(1) } };"
        "await A().turn(alarms()[0], true); out({off, on: { row: alarms()[0], reminder: rows.get(1) }});"
    )
    assert got["off"]["row"]["on"] is False and got["off"]["reminder"]["done"] is True
    assert got["off"]["reminder"]["recurring"] == "none", "a ticked repeat would be rolled on"
    assert got["on"]["row"]["on"] is True and got["on"]["row"]["id"] == 1, "the same reminder, not a second one"
    assert got["on"]["reminder"]["done"] is False and got["on"]["reminder"]["recurring"] == "FREQ=WEEKLY;BYDAY=MO"


@needs_node
def test_snooze_waits_ten_minutes_and_dismiss_goes_to_the_next_day_or_off():
    got = _api(
        "await A().set('07:30', 'Run', [1]); await A().set('08:00', 'Once', []);"
        "await A().snooze(alarms()[0]); const snoozed = { row: alarms()[0], due: rows.get(1).due_at };"
        "await A().dismiss(alarms()[0]); const next = { row: alarms()[0], due: rows.get(1).due_at };"
        "await A().dismiss(alarms()[1]); out({snoozed, next, once: { row: alarms()[1], done: rows.get(2).done }});"
    )
    assert got["snoozed"]["due"] == "2023-11-14T22:23:20.000Z" and got["snoozed"]["row"]["snooze"] == NOW + 600_000
    assert got["next"]["due"] == "2023-11-20T07:30:00.000Z" and "snooze" not in got["next"]["row"]
    assert got["once"]["done"] is True and got["once"]["row"]["on"] is False


@needs_node
def test_every_change_to_an_alarm_can_be_undone():
    got = _api(
        "await A().set('07:30', 'Run', [1]); await A().turn(alarms()[0], false); const off = alarms()[0].on;"
        "await sandbox.undo(); const offUndone = { on: alarms()[0].on, done: rows.get(1).done };"
        "await A().set('09:00', 'Swim', [], alarms()[0]); await sandbox.undo(); const edit = { row: alarms()[0], text: rows.get(1).text };"
        "await A().dismiss(alarms()[0]); await sandbox.undo(); out({off, offUndone, edit, again: alarms()[0], due: rows.get(1).due_at});"
    )
    assert got["off"] is False and got["offUndone"] == {"on": True, "done": False}
    assert got["edit"]["row"]["time"] == "07:30" and got["edit"]["text"] == "Run"
    #: A past time cannot be set again, so an undone Dismiss rings a minute later.
    assert got["again"]["snooze"] == NOW + 60_000 and got["due"] == "2023-11-14T22:14:20.000Z"


@needs_node
def test_a_snoozed_repeating_alarm_ticked_off_goes_back_to_its_time_once():
    got = _api(
        "await A().set('07:30', 'Run', [1]); await A().snooze(alarms()[0]);"
        "rows.get(1).due_at = '2023-11-20T22:23:20.000Z';"
        "await A().read(); const due = rows.get(1).due_at; calls.length = 0;"
        "await A().read(); await A().read(); out({due, row: alarms()[0], more: calls.length});"
    )
    assert got["due"] == "2023-11-20T07:30:00.000Z"
    assert "roll" not in got["row"] and got["more"] == 0, "the mark is not kept, so it is not put back again"


@needs_node
def test_a_removed_alarm_bins_its_reminder_and_undo_brings_both_back():
    got = _api(
        "await A().set('07:30', 'Run', []); await A().remove(alarms()[0]);"
        "const gone = { n: alarms().length, live: rows.size };"
        "await sandbox.undo(); out({gone, back: { n: alarms().length, live: rows.size }});"
    )
    assert got["gone"] == {"n": 0, "live": 0} and got["back"] == {"n": 1, "live": 1}


@needs_node
def test_a_reminder_ticked_or_edited_in_reminders_shows_in_the_row():
    got = _api(
        "await A().set('07:30', 'Run', []); await A().set('08:00', 'Swim', []);"
        "rows.get(1).done = true; rows.get(2).due_at = '2023-11-16T09:15:00.000Z'; rows.get(2).text = 'Swim early';"
        "const found = await A().read(); out({found: found.map((a) => [a.time, a.label, a.on])});"
    )
    assert got["found"] == [["07:30", "Run", False], ["09:15", "Swim early", True]]


@needs_node
def test_an_alarm_set_before_the_list_is_taken_in_and_another_spaces_is_kept():
    other = '[{"id": 90, "time": "05:00", "days": [], "label": "Elsewhere", "on": true, "space": "2"}, {"id": "x", "time": "nonsense"}]'
    got = _api(
        "rows.set(7, { id: 7, text: 'Alarm', due_at: '2023-11-15T06:45:00.000Z', recurring: 'none', done: false });"
        "rows.set(8, { id: 8, text: 'Call home', due_at: '2023-11-15T06:45:00.000Z', recurring: 'none', done: false });"
        "const found = await A().read(); out({found: found.map((a) => a.id), kept: alarms().map((a) => [a.id, a.space])});",
        stored={"utility-alarms": other},
    )
    assert got["found"] == [7], "an ordinary reminder is not an alarm"
    assert got["kept"] == [[90, "2"], [7, "1"]]


@needs_node
def test_an_alarm_from_before_the_mark_is_marked_and_stays_at_its_time():
    """Quiet hours let a marked alarm ring (L-general-4740); the mark moves nothing."""
    row = '{"id": %d, "time": "06:45", "days": [], "label": "Up", "on": true, "space": "1"}'
    got = _api(
        "const r = (id, day) => rows.set(id, { id, text: 'Up', due_at: `2023-11-${day}T06:45:00.000Z`, recurring: 'none', done: false, kind: 'reminder' });"
        "r(7, 15); r(8, 22); await A().read();"
        "out({rows: [7, 8].map((id) => [rows.get(id).kind, rows.get(id).due_at])});",
        stored={"utility-alarms": f"[{row % 7}, {row % 8}]"},
    )
    assert got["rows"] == [["alarm", "2023-11-15T06:45:00.000Z"], ["alarm", "2023-11-22T06:45:00.000Z"]]


@needs_node
def test_laps_are_numbered_with_their_split_and_the_fastest_and_slowest_named():
    got = _run(
        "const laps = (l) => run(`utilityOps.lapRows(${JSON.stringify(l)}).map((r) => [r.n, r.split, r.total, r.mark])`);"
        "out({three: laps([5000, 8000, 20000]), one: laps([5000]), same: laps([5000, 10040]), none: laps([])});",
        now=NOW,
    )
    assert got["three"] == [[3, 12000, 20000, "Slowest"], [2, 3000, 8000, "Fastest"], [1, 5000, 5000, ""]], "newest first"
    assert got["one"] == [[1, 5000, 5000, ""]], "one lap is neither"
    assert [r[3] for r in got["same"]] == ["", ""], "equal to the tenth that is shown"
    assert got["none"] == []


@needs_node
def test_a_finished_timer_is_kept_until_it_is_dismissed():
    got = _run(
        "run('startUtilityTimer(1)'); now += 61_000; tick();"
        "const done = run('utilityOps.done.map((d) => [d.name, d.len])'); run('utilityOps.dismiss(utilityOps.done[0].id)');"
        "out({done, after: run('utilityOps.done.length'), running: run('utilityClocks.length')});",
        now=NOW,
    )
    assert got["done"] == [["1 minute", 60_000]] and got["after"] == 0 and got["running"] == 0


@needs_node
def test_a_minute_is_added_to_a_running_and_to_a_held_timer_and_reset_keeps_it():
    got = _run(
        "run('startUtilityTimer(5)'); run('utilityOps.addMinute(utilityClocks[0])'); const going = run('utilityClockSeconds(utilityClocks[0])');"
        "run('utilityOps.pause(utilityClocks[0])'); run('utilityOps.addMinute(utilityClocks[0])'); const held = run('utilityClockSeconds(utilityClocks[0])');"
        "run('utilityOps.reset(utilityClocks[0])'); out({going, held, reset: run('utilityClockSeconds(utilityClocks[0])')});",
        now=NOW,
    )
    assert got == {**got, "going": 360, "held": 420, "reset": 420}


def test_picking_a_day_does_not_set_the_alarm():
    # `smallButton` makes a submit button inside a form: a press on "Mon" set an alarm (seen in the browser, 2026-12-22).
    form = frontend_text("clock-panel.js").split("function alarmForm(", 1)[1].split("\n  }\n", 1)[0]
    assert form.count('.type = "button"') == 2 and 'set.type = "submit"' in form


@needs_node
def test_an_alarm_can_be_set_for_tomorrow_or_a_date_and_rings_once():
    #: L-timeline-3161: picking a weekday for tomorrow made a weekly alarm.
    got = _api(
        "const a = A(); await a.set('07:00', 'Flight', [], null, '2023-11-20'); const first = [...rows.values()][0];"
        "const made = {...alarms()[0]}; await a.turn(made, false); await a.turn(alarms()[0], true);"
        f"out({{due: first.due_at, rec: first.recurring, date: made.date, again: rows.get(made.id).due_at,"
        f" words: a.when(new Date('2023-11-25T07:00:00Z'), {NOW}),"
        " past: a.next('07:00', [], Date.now(), '2023-11-01')});"
    )
    assert got["due"] == got["again"] == "2023-11-20T07:00:00.000Z" and got["rec"] == "none"
    assert got["date"] == "2023-11-20" and got["past"] is None
    assert "25" in got["words"], "a day more than a week off is said with its date"


def test_the_alarm_form_has_a_date_that_gives_way_to_repeat_days():
    js = frontend_text("js/clock-panel.js")
    assert 'date.type = "date"' in js and 'once.classList.toggle("hidden", picked.size > 0)' in js


@needs_node
def test_changing_an_alarm_keeps_the_days_its_reminder_leaves_out():
    """L-general-6351: set in Reminders, "weekdays, not on public holidays" lost its holidays at the alarm's next change."""
    got = _api(
        "await A().set('07:30', 'Work', [1, 2, 3, 4, 5]);"
        "rows.get(1).recurring = 'FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;HOLIDAYS=NZ;UNTIL=20271231';"
        "const [row] = await A().read(); await A().set('08:00', 'Work', row.days, row);"
        "out({days: row.days, rule: rows.get(1).recurring});"
    )
    assert (got["days"], got["rule"]) == ([1, 2, 3, 4, 5], "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;HOLIDAYS=NZ;UNTIL=20271231")
