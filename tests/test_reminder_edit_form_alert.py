"""Brief 101b: the reminder edit form can change and clear an alert.

An alert was set by words only ("dentist tomorrow 3pm, 1 day before"); the
inline edit form had text, time, priority and repeat, and no way to change or
remove it. The form is built by DOM code the suite cannot run, so this holds
the shape: a select named Alert whose values are the API's minutes (0 is
none), sent on Save, and put back by Undo.
"""

from __future__ import annotations

import re

from tests._app_js import JS_DIR


def _form() -> str:
    source = (JS_DIR / "reminder-edit.js").read_text(encoding="utf-8")
    match = re.search(r"^  function reminderEditForm\(reminder, leave = null\) \{.*?^  \}", source, re.S | re.M)
    assert match, "reminderEditForm is gone"
    return match.group(0)


def _choice() -> str:
    """The alert select, one function for the edit form and the calendar's add sheet (L-general-4718)."""
    source = (JS_DIR / "reminder-edit.js").read_text(encoding="utf-8")
    match = re.search(r"^  function alertChoice\(now = 0, words = \"\"\) \{.*?^  \}", source, re.S | re.M)
    assert match, "alertChoice is gone"
    return match.group(0)


def test_the_form_has_an_alert_select_with_a_no_alert_choice():
    form = _form()
    assert "alertSelect = alertChoice(alertNow, reminder.alert_words)" in form
    assert 'select.title = "Alert"' in _choice()
    assert '[0, "No alert"]' in _choice()
    #: Every field stands under its own word (2026-12-22), the buttons last.
    for field in ('editField("When", dueInput', 'editField("Repeat", recurringSelect)', 'editField("Alert", alertSelect)', 'editField("Priority", prioritySelect)', 'editField("Importance", importanceSelect)'):
        assert field in form, field
    assert form.index('editField("Details", descriptionInput') < form.index("      row\n    );")


def test_save_sends_the_alert_and_undo_puts_the_old_one_back():
    form = _form()
    assert "alert_minutes: Number(alertSelect.value)" in form
    assert "alert_minutes: alertNow" in form, "the undo snapshot must carry the old alert (0 when none)"


def test_an_alert_the_menu_has_no_word_for_is_kept():
    assert "presets.push([now" in _choice()


def test_every_field_in_the_edit_row_takes_one_height_and_no_margin():
    #: Sh1 P4: the fields measured one height with 0px margins. The height lived in a loop of inline
    #: styles; it is one rule for the add form and the edit form now (reminders-lazy.css, 2026-12-22),
    #: which grows to the touch target on a phone (L193).
    form = _form()
    assert ".style." not in form
    css = (JS_DIR.parent / "css" / "reminders-lazy.css").read_text(encoding="utf-8")
    fields = css[css.index(':is(.reminder-form, .reminder-edit) :where(.select-opener):is(input:not([type="checkbox"]), .select-opener) {') :]
    assert "height: max(var(--control-h-body), var(--target-min));" in fields[: fields.index("}")]
    whole = css[css.index(':where(.select-opener):is(input:not([type="checkbox"]), select, textarea, .select-shell, .select-opener) {') :]
    assert "margin: 0;" in whole[: whole.index("}")]
