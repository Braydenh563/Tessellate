"""Source text: two faults on Reminders that only a browser shows (the owner and the Playwright flow, 2026-12-22).

The row clipped at its own edge, so the tick's focus ring and every field's in the row's form lost their sides. And the
form's Add asked "Remind you when?" beside a time it already showed, and saved nothing.
"""

from tessellate.ai.reading import DATED_SURFACES
from tests._app_js import JS_DIR, frontend_text


def test_a_reminders_row_never_cuts_what_stands_at_its_edge() -> None:
    css = (JS_DIR.parent / "css" / "reminders-lazy.css").read_text(encoding="utf-8")
    row = css.split("#reminder-groups .entry-list > li {", 1)[1].split("}", 1)[0]
    assert "overflow: visible" in row


def test_the_forms_add_takes_its_own_time_when_the_words_name_none() -> None:
    edit = frontend_text("quickadd-edit.js")
    assert f'const QA_NOTHING_SAID = "{DATED_SURFACES["reminder"]}";' in edit, "the form waits for the reader's own words"
    asks = edit.split("function qaFormAsks(slots) {", 1)[1].split("\n  }", 1)[0]
    assert "slots.ask !== QA_NOTHING_SAID" in asks
