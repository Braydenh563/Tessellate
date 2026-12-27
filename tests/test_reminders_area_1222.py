"""Source text: the grouping runs in node; the bar, the form and the styles are markup with no server behind them.

The Reminders page as TIMELINE_PLAN section 13 rebuilt it: groups by day, quiet rows, one bar, the alert in the add form."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path

import pytest

from tests._app_js import script_file_text
from tests._clock import SUITE_NOW

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "frontend" / "css"
PAGE = (ROOT / "frontend" / "surfaces" / "reminders.html").read_text(encoding="utf-8")


def _groups(rows: list[dict]) -> dict[str, list[str]]:
    node = shutil.which("node")
    if not node:
        pytest.skip("needs node")
    shell = script_file_text("shell-reminders.js")
    start = shell.index("loadReminders.group = function")
    body = shell[start : shell.index("\n};\n", start) + 4]
    now = int(SUITE_NOW.timestamp() * 1000)
    script = f"""
const Real = Date; const NOW = {now};
globalThis.Date = class extends Real {{ constructor(...a) {{ a.length ? super(...a) : super(NOW); }} static now() {{ return NOW; }} }};
const loadReminders = {{}};
const reminderDueText = {{ over: (r) => new Date(r.end_at || r.due_at) }};
{body}
const out = {{}};
for (const [name, list] of Object.entries(loadReminders.group({json.dumps(rows)}))) out[name] = list.map((r) => r.text);
console.log(JSON.stringify(out));
"""
    run = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, env={"TZ": "UTC", "PATH": "/usr/bin:/bin"})
    assert run.returncode == 0, run.stderr[-500:]
    return json.loads(run.stdout)


def _at(**delta: float) -> str:
    return (SUITE_NOW + timedelta(**delta)).isoformat()


def test_what_is_open_is_grouped_by_how_many_days_off_it_is():
    rows = [
        {"text": "late", "due_at": _at(hours=-1)},
        {"text": "tonight", "due_at": _at(hours=11)},
        {"text": "after midnight", "due_at": _at(hours=12)},
        {"text": "tomorrow night", "due_at": _at(hours=35)},
        {"text": "in two days", "due_at": _at(hours=36)},
        {"text": "in seven", "due_at": _at(days=7)},
        {"text": "in eight", "due_at": _at(days=8)},
        {"text": "ticked", "due_at": _at(days=1), "done": True},
        {"text": "on now", "due_at": _at(hours=-1), "end_at": _at(hours=1), "kind": "event"},
    ]
    assert _groups(rows) == {
        "Overdue": ["late"],
        "Today": ["tonight", "on now"],
        "Tomorrow": ["after midnight", "tomorrow night"],
        "Next 7 days": ["in two days", "in seven"],
        "Later": ["in eight"],
        "Done": ["ticked"],
    }


def test_every_group_is_drawn_in_order():
    shell = script_file_text("reminder-edit.js")  # with the page's own file since a start draws no list (L-general-8553)
    drawn = json.loads(re.search(r"for \(const label of (\[[^\]]+\])\)", shell[shell.index("function drawReminderGroups") :])[1])
    assert drawn == ["Overdue", "Today", "Tomorrow", "Next 7 days", "Later", "Done", "Done recently"]


def test_a_row_under_a_day_says_the_clock_alone():
    shell = script_file_text("shell-reminders.js")
    facts = shell[shell.index("reminderItem.facts = (") :][:1900]
    assert '["Today", "Tomorrow"].includes(label)' in facts and "toLocaleTimeString" in facts


def test_a_repeated_row_action_is_not_in_the_accent():
    css = (CSS / "reminders-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"#reminder-groups \.entry-actions > button,\s*#reminder-groups \.entry-actions > button > \.ph \{([^}]*)\}", css)
    assert rule and "color: var(--muted)" in rule[1]


def test_the_edit_form_adds_no_room_of_its_own():
    """24px under the heading and 48 before the next one: the row pads it already."""
    css = (CSS / "reminders-lazy.css").read_text(encoding="utf-8")
    assert not re.search(r"(?m)^\.reminder-edit \{\s*padding", css)


def test_the_tab_count_never_covers_the_word():
    """At 1024 the badge stood over the last 16px of "Reminders"; only the phone's glyphs take it on the corner."""
    css = (CSS / "10-responsive.css").read_text(encoding="utf-8")
    at = [m.start() for m in re.finditer(r"#tab-bar \.tab-badge \{", css)]
    assert len(at) == 2
    wide, phone = (css[i : css.index("}", i)] for i in at)
    assert "absolute" not in wide and "absolute" in phone


def test_the_add_form_can_set_the_alert_the_edit_form_has():
    offered = re.search(r'<select id="reminder-alert".*?</select>', PAGE, re.S)[0]
    edit = script_file_text("reminder-edit.js")
    presets = re.findall(r"\[(\d+), \"([^\"]+)\"\]", edit[edit.index("function alertChoice") :][:400])
    assert re.findall(r'<option value="(\d+)">([^<]+)<', offered) == presets
    assert 'alert_minutes: Number($("reminder-alert").value) || null' in edit
    assert '$("reminder-alert").value = "0"' in edit


def test_the_clock_in_the_head_opens_the_clock():
    assert re.search(r'<button type="button" id="reminder-clock"', PAGE)
    assert 'openClockPanel("timer")' in script_file_text("reminder-month.js")


def test_a_phone_has_the_clock_in_the_more_menu():
    """Under 1100px the form, and the time in its head, is in a sheet: nothing on the page led to the Clock."""
    menu = PAGE[PAGE.index('id="reminders-more-menu"') :][:900]
    assert 'id="reminders-open-clock"' in menu
    assert '"reminders-open-clock"' in script_file_text("reminder-month.js")


def test_a_late_day_is_a_ring_and_says_so():
    """Late and coming days were one dot in two colours, 1.10:1 apart."""
    css = (CSS / "reminders-lazy.css").read_text(encoding="utf-8")
    rule = re.search(r"\.timeline-monthday\.is-late::after \{([^}]*)\}", css)[1]
    assert "border" in rule and "background: none" in rule
    assert "overdue`" in script_file_text("reminder-month.js")


def test_a_row_is_two_tab_stops_and_its_buttons_say_which_reminder():
    shell = script_file_text("shell-reminders.js")
    quick = shell[shell.index("const quick = (") :][:700]
    assert "tabIndex = -1" in quick and "aria-label" in quick and quick.count("  quick(") == 3
    triage = script_file_text("reminder-triage.js")
    assert re.search(r"for \(const button of \[move, keep, drop\]\) button\.setAttribute\(\"aria-label\"", triage)


def test_escape_keeps_what_was_typed_in_the_edit_form():
    edit = script_file_text("reminder-edit.js")
    assert "close(changed(wrap))" in edit
    assert "const changed = (form) => JSON.stringify(read(form)) !== JSON.stringify(form.was);" in edit
    assert re.search(r'smallButton\("Cancel", "", \(\) => close\(false\)\)', edit)


def test_triage_closes_when_nothing_is_left():
    """It stood empty over the toast, whose Undo was behind the scrim."""
    triage = script_file_text("reminder-triage.js")
    assert "if (remaining().length) paint(); else close?.();" in triage


def test_the_clock_opens_at_its_top():
    clock = script_file_text("clock-panel.js")
    assert 'querySelector(".clock-main"))?.focus({ preventScroll: true });' in clock
