"""Source text: the copy is made by the browser through POST /reminders, so the menu row and the body it sends are read here; L-timeline-1722, a reminder's menu has Duplicate.

Driven on a served app: Water plants duplicated -> 5 open rows to 6, the copy's due
time and priority the same as the original's; Ctrl+Z -> 5 again.
"""

from pathlib import Path

from tests._app_js import app_js_text

EDIT = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "reminder-edit.js").read_text(encoding="utf-8")


def test_the_menu_offers_duplicate():
    text = app_js_text()
    row = text[text.index('"ph:copy-simple Duplicate"') :][:200]
    assert "loadReminders.duplicate(reminder)" in row


def test_the_copy_keeps_every_detail_and_is_undoable():
    body = EDIT[EDIT.index("loadReminders.duplicate = async") :][:1600]
    for key in ("entry_id", "document_id", "priority", "recurring", "alert_minutes", "location", "people", "importance", "kind"):
        assert f'"{key}"' in body, key
    assert "reminderMadeUndo(made)" in body
    # A past or done reminder's copy is not sent with a past time (the server refuses one).
    assert "!reminder.done && was > now ? was" in body
