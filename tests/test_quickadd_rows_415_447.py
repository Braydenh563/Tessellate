"""Source text: quick add's held-day join and the reminders form's error line
are client behaviour with no route, so the check reads quickadd.js.

L-ui-modernisation-415: a held day from an unfinished reminder joined the next
recurring one ("every monday at 9am" was saved on the held day), because a
recurrence span was not counted as naming a day.
L-ui-modernisation-447: the form's error and aria-invalid stayed after a
reminder was added through the magic field."""

from __future__ import annotations

import re
from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "quickadd.js").read_text(encoding="utf-8")


def _body(name: str) -> str:
    start = SRC.index(f"function {name}(")
    end = SRC.index("\n  }\n", start)
    return SRC[start:end]


def test_a_recurrence_is_not_a_bare_time_so_no_held_day_joins_it():
    body = _body("qaResume")
    guard = re.search(r"if \(slots\.time && (.+)\) \{", body).group(1)
    assert "!slots.recurring" in guard and '"recurrence"' in guard


def test_a_line_with_its_own_question_does_not_take_the_held_day():
    """"31 February at noon" after "three days before Christmas" took Christmas's day and then showed a raw error."""
    guard = re.search(r"if \(slots\.time && (.+)\) \{", _body("qaResume")).group(1)
    assert "!slots.ask" in guard


def test_a_magic_field_add_clears_the_forms_error():
    body = _body("magicAddReminder")
    assert body.index("reminderFormClear()") > body.index('apiJson("/reminders"')
