"""Source text: L-ui-modernisation-6967, Reminders rows and one place to add. The live numbers are in the CHANGELOG line."""

from __future__ import annotations

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def _read(name: str) -> str:
    return (FRONTEND / name).read_text(encoding="utf-8")


def test_the_form_head_says_the_time_and_leaves_the_day_to_the_month():
    assert "clock-date" not in _read("surfaces/reminders.html") + _read("css/reminders-lazy.css") + _read("js/shell-reminders.js")


def test_new_reminder_is_the_one_filled_button_at_every_width():
    css = _read("css/reminders-lazy.css")
    wide = css[: css.index("/* Below 1100 the list is the page")]
    assert "#reminders-new" not in wide
    assert 'classList.toggle("ghost", wide.matches)' in _read("js/reminder-month.js")


def test_facts_are_words_without_an_icon_each():
    js = _read("js/shell-reminders.js")
    facts = js[js.index("reminderItem.facts = ") : js.index("function reminderTarget(")]
    assert not re.search(r'[`"]ph:', facts) and "setLabel(" not in facts and "ph ph-" not in facts


def test_the_blocked_line_is_said_once():
    js = _read("js/reminder-notify.js")
    assert "line.checkVisibility()" in js and 'prefs.get("notifOff") && !saidHere' in js
