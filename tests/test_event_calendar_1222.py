"""An event on the calendar is one block from its start to its end, added in plain words and kept whole.

L-general-4710 to 4725 (the reminders and calendar audit of 2026-12-22), the browser's half: the shapes are run in node,
and what only a page can show is pinned by the line that does it. The server's half is `test_event_moves_1222.py`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests import _js_scope
from tests._app_js import JS_DIR, day_words_js

node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _js(name: str) -> str:
    return _js_scope.unwrapped((JS_DIR / name).read_text(encoding="utf-8"))


def _fn(source: str, name: str) -> str:
    match = re.search(rf"^( *)(?:async )?function {name}\(.*?^\1\}}", source, re.S | re.M)
    assert match, f"{name} is gone"
    return match.group(0)


def _run(script: str):
    env = {"TZ": "UTC", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/node22/bin"}
    return json.loads(subprocess.run([shutil.which("node"), "-e", script], capture_output=True, text=True, check=True, env=env).stdout)


BLOCKS = _js("timeline-cal-blocks.js")
MINUTES_OF = re.search(r"^ *const minutesOf = .*$", BLOCKS, re.M).group(0)
LEAST = re.search(r"const LEAST = (\d+)", BLOCKS).group(1)
CALENDAR = _js("timeline-calendar.js")
ADD = _js("timeline-cal-add.js")
FORM = _js("reminder-edit.js")
STATUS = _js("status.js")
TIMELINE = _js("timeline.js")


def _lay(rows: list[tuple], tails: list[tuple] = ()):
    """`(title, start, end)` in hours of one day, as the columns `lay` gives them."""
    script = f"""
const MINUTE = 60000, LEAST = {LEAST};
{MINUTES_OF}
{_fn(BLOCKS, "lay")}
const at = (h) => new Date(Date.UTC(2026, 11, 22, 0, h * 60));
const row = ([title, from, to]) => ({{ title, when: at(from), end: to === null ? null : at(to), event: to !== null }});
const out = lay({json.dumps(rows)}.map(row), {json.dumps(list(tails))}.map(row));
process.stdout.write(JSON.stringify(out.map((o) => [o.row.title, o.from, o.to, o.lane, o.lanes])));
"""
    return {one[0]: one[1:] for one in _run(script)}


@node
def test_an_event_is_one_block_from_its_start_to_its_end():
    assert _lay([("Conference", 9, 12)]) == {"Conference": [540, 720, 0, 1]}


@node
def test_events_at_once_stand_side_by_side_and_the_next_has_the_width_back():
    laid = _lay([("Conference", 9, 12), ("Lunch", 11, 13), ("Call", 11.5, None), ("Walk", 15, 16)])
    assert {name: at[2:] for name, at in laid.items()} == {"Conference": [0, 3], "Lunch": [1, 3], "Call": [2, 3], "Walk": [0, 1]}


@node
def test_a_block_that_ends_as_another_starts_does_not_narrow_it():
    laid = _lay([("One", 9, 10), ("Two", 10, 11)])
    assert laid["One"][3] == laid["Two"][3] == 1


@node
def test_an_evening_past_midnight_goes_on_at_the_top_of_the_next_day_and_ends_at_midnight_on_its_own():
    assert _lay([("Party", 22, 26)])["Party"][:2] == [1320, 1440]
    assert _lay([], [("Party", -2, 2)])["Party"][:2] == [0, 120]


@node
def test_the_foot_moves_the_end_in_quarters_of_an_hour_and_never_past_the_day():
    script = f"""
const QUARTER = 15;
{MINUTES_OF}
{_fn(BLOCKS, "endAt")}
const row = {{ when: new Date("2026-12-22T09:00:00Z") }};
process.stdout.write(JSON.stringify([700, 727, 300, 5000].map((m) => endAt(row, m).toISOString().slice(11, 16))));
"""
    assert _run(script) == ["11:45", "12:00", "09:15", "23:59"]


def _fields(slots: dict | None, typed: dict | None = None) -> dict:
    held = {"date": "2026-12-23", "time": "14:00", "endDate": "", "endTime": "", "allDay": False, **(typed or {})}
    return _run(f"""
{_fn(ADD, "timelineCalAddFields")}
{_fn(ADD, "timelineCalAddEventFields")}
process.stdout.write(JSON.stringify(timelineCalAddEventFields({json.dumps(slots)}, {json.dumps(held)})));
""")


@node
def test_from_nine_to_eleven_said_in_the_afternoon_cell_is_nine_to_eleven():
    own = {"clock_said": True, "due_at": "2026-12-22T09:00", "end_at": "2026-12-22T11:00", "length": 120}
    at = _fields({"all": True, "time": "09:00", "reading": {"slots": own, "spans": []}})
    assert (at["date"], at["time"], at["endDate"], at["endTime"]) == ("2026-12-23", "09:00", "2026-12-23", "11:00")


@node
def test_a_length_with_no_clock_starts_at_the_cells_own_time():
    at = _fields({"all": True, "reading": {"slots": {"length": 90}, "spans": []}})
    assert (at["time"], at["endTime"]) == ("14:00", "15:30")


@node
def test_all_day_ticks_the_box_and_words_with_no_time_leave_the_fields_standing():
    assert _fields({"all": True, "reading": {"slots": {"all_day": True, "due_at": "2026-12-22T00:00"}, "spans": []}})["allDay"] is True
    assert _fields(None) == {"date": "2026-12-23", "time": "14:00", "endDate": "", "endTime": "", "allDay": False}


@node
def test_a_whole_day_says_so_in_the_list_and_rings_in_the_morning():
    body = STATUS[STATUS.index("reminderDueText.whole = ") : STATUS.index("//: **On time, not up to a minute late**")]
    said = _run(f"""
const reminderDueText = (d) => new Date(d).toISOString().slice(0, 16);
const clockOptions = Object.assign(() => ({{}}), {{ formatter: (o) => new Intl.DateTimeFormat("en-US", {{ ...o }}) }});
{day_words_js()}
{body}
const at = (d, h, m = 0) => new Date(Date.UTC(2026, 11, d, h, m));
const row = {{ kind: "event", due_at: at(22, 0).toISOString(), end_at: at(22, 23, 59).toISOString() }};
process.stdout.write(JSON.stringify([reminderDueText.span(at(22, 9), at(22, 12)), reminderDueText.span(at(22, 0), at(22, 23, 59)),
  reminderDueText.over(row).toISOString(), new Date(reminderDueText.rings(row)).toISOString()]));
""")
    assert re.sub(r"\s", " ", said[0]).endswith("9:00 AM to 12:00 PM")
    assert said[1].endswith(", all day")
    assert said[2:] == ["2026-12-22T23:59:00.000Z", "2026-12-22T09:00:00.000Z"]


@node
def test_the_strip_of_days_goes_on_while_something_is_ahead():
    month = TIMELINE[TIMELINE.index("const timelineMonth = {") :]
    month = month[: month.index("\n};") + 3]
    got = _run(f"""
const timelineBucketKey = (d) => new Date(d).toISOString().slice(0, 10);
const day = (n) => new Date(Date.now() + n * 864e5);
let timelineRows = [];
{month}
const none = timelineMonth.last() === timelineBucketKey(new Date());
timelineRows = [{{ when: day(5) }}, {{ when: day(2) }}, {{ when: day(-3) }}];
process.stdout.write(JSON.stringify([none, timelineMonth.last() === timelineBucketKey(day(5))]));
""")
    assert got == [True, True]


def test_the_form_has_an_end_that_follows_the_start_and_refuses_one_before_it():
    body = _fn(FORM, "eventTimes")
    assert '"Ends"' in body and '"All day"' in body
    assert "keepLength(dueInput, end);" in body and "keepLength(firstDay, lastDay);" in body
    assert "The event ends before it starts." in body


def test_a_press_on_a_reminder_opens_a_card_at_it_not_another_page():
    assert 'if (row.kind === "reminder") return timelineBlocks.card(row, item);' in _fn(CALENDAR, "timelineCalOpenRow")
    card = _fn(BLOCKS, "card")
    #: The list's own acts, so each has the list's Undo.
    for act in ("loadReminders.tick(", "loadReminders.binOne(", "edit(reminder, opener)", "wireHelpPopover(opener, panel)"):
        assert act in card


def test_a_coming_time_of_a_repeat_is_drawn_but_only_the_next_one_moves():
    item = _fn(CALENDAR, "timelineCalItem")
    assert '"is-repeat"' in item and "row.repeat" in item
    assert "body.coming" in CALENDAR or "coming" in _fn(CALENDAR, "paintTimelineCalendar")


def test_the_files_the_add_sheet_uses_are_there_before_it_opens():
    body = _fn(CALENDAR, "timelineCalAdd")
    for name in ("shell-reminders-late", "reminder-edit", "timeline-cal-blocks"):
        assert f'lazyScript("/js/{name}.js")' in body


def test_the_phones_calendar_list_runs_forward_and_opens_at_today_or_the_day_asked_for():
    # Intent moved (TIMELINE_PLAN decision 34): the day asked for is the day picked in the month over the list, so the list
    # begins with it and is not scrolled to it.
    body = _fn(BLOCKS, "agenda")
    assert "a.when - b.when" in body and "const picked = timelineCal.focus;" in body
    assert "const ahead = rows.filter((row) => on(row) >= picked);" in body and "paintTimelineFeed(ahead, picked);" in body
    assert "timelineCal.focus = key;" in _fn(CALENDAR, "timelineCalendarOn"), "the day asked for is the day picked"


def test_calendar_stays_on_the_phones_bar():
    """Read from the source: what folds is measured by a browser's layout, which this suite has none of."""
    html = (JS_DIR.parent / "surfaces" / "timeline.html").read_text(encoding="utf-8")
    assert re.search(r'id="timeline-view-seg"[^>]*data-dock-keep', html)
    assert "!child.dataset.dockKeep" in _js("phone-dock-folding.js")
