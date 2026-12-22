"""Source text: quick add's held-day join and the reminders form's error line
are client behaviour with no route, so the check reads quickadd.js.

L-ui-modernisation-447: the form's error and aria-invalid stayed after a
reminder was added through the magic field."""

from __future__ import annotations

from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "quickadd.js").read_text(encoding="utf-8")


def _body(name: str) -> str:
    start = SRC.index(f"function {name}(")
    end = SRC.index("\n  }\n", start)
    return SRC[start:end]


def test_a_line_with_its_own_question_is_asked_not_given_the_usual_hour():
    """A day alone takes the usual hour (L-general-4671, the held day of 415 gone with the question); "31 February" still asks."""
    assert "slots.ask" in _body("qaAssume")


def test_a_magic_field_add_clears_the_forms_error():
    body = _body("magicAddReminder")
    assert body.index("reminderFormClear()") > body.index('apiJson("/reminders"')
