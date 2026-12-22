"""Source text: the reminder scripts run in no browser under pytest. The edit form keeps what was typed (bug hunt, 2026-12-22)."""

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]

SHELL = frontend_text("shell-reminders.js")
EDIT = frontend_text("reminder-edit.js")


def test_the_row_being_edited_is_not_rebuilt_by_the_clock():
    """Its signature held `relativeWhen`, so the form was made again every minute with the saved words."""
    assert 'const sig = editingReminderId === reminder.id ? "edit" : `${label}|${relativeWhen(' in SHELL


def test_an_open_form_is_given_back_until_save_or_cancel():
    body = EDIT[EDIT.index("function reminderEditForm(") :]
    assert "if (forms.has(reminder.id)) return forms.get(reminder.id);" in body
    assert body.count("forms.delete(reminder.id)") == 2
    #: Only once the save is kept: a refused one keeps the form.
    assert body.index("await reminderPutUndoably(") < body.index("forms.delete(reminder.id)")


def test_the_focus_returns_to_the_very_field():
    assert "if (held.el.isConnected) return held.el.focus({ preventScroll: true });" in SHELL


def test_a_tick_that_fails_puts_the_box_back_and_says_so():
    assert ".catch((e) => ((checkbox.checked = reminder.done), toast(e.message, true), false)) === false) return;" in SHELL
    assert "error.status === 409 || toast(error.message, true)" in EDIT


def test_a_window_narrowed_mid_sentence_keeps_the_form():
    """Below 1100 the form on the page is `display: none`: the words and the caret went out of sight."""
    js = EDIT
    at = js.index('matchMedia(REMINDER_SHEET).addEventListener("change"')
    body = js[at : js.index("\n});", at)]
    assert 'contains(document.activeElement)' in body and "reminderComposeSheetClose()" in body
    assert body.index("reminderComposeSheetClose()") < body.index("openReminderCompose()")


def test_every_name_the_reminder_form_file_hands_out_is_in_it():
    """The outcome prompt and the triage moved to reminder-triage.js and their names stayed in the export,
    so reminder-edit.js threw as it loaded: no edit form, no snooze. Source text: no browser under pytest."""
    source = (ROOT / "frontend/js/reminder-edit.js").read_text(encoding="utf-8")
    exports = re.findall(r"Object\.assign\((?:window|snoozeReminderTo), \{([^}]*)\}\);", source)
    names = [part.split(":")[-1].strip() for block in exports for part in block.split(",") if part.strip()]
    assert names and [n for n in names if not re.search(rf"(?:function|const|let) {n}\b", source)] == []
