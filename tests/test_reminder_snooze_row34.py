"""WORLD_CLASS_PLAN D8 (section 8, row 34): snooze 10m, 1h and tomorrow, and the
reminder row on the notes' row recipe."""

from __future__ import annotations

from pathlib import Path
import pytest
from tests._clock import SUITE_NOW, pin_clock
from tests._js_run import function, run


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """Data here is built from SUITE_NOW, and the app reads the same pinned clock."""
    pin_clock(monkeypatch, SUITE_NOW)

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "shell-reminders.js").read_text(encoding="utf-8")


def test_a_reminder_snoozes_ten_minutes_an_hour_and_to_tomorrow():
    row = JS[JS.index("function reminderItem(") : JS.index("function reminderTarget(")]
    assert "Snooze ${presetDate.snooze()} minutes" in row and "inMinutes(presetDate.snooze())" in row
    #: All three are in the ⋯ too, the way a phone and a keyboard reach them (2026-12-22).
    assert '"Snooze one hour"' in row and "Snooze 1 hour" in row and "Snooze to tomorrow" in row and 'presetDate("tomorrow")' in row


def test_the_reminder_row_is_the_notes_row_recipe():
    edit = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "reminder-edit.js").read_text(encoding="utf-8")
    groups = edit[edit.index("loadReminders.draw = ") :]
    assert 'ul.className = "entry-list";' in groups
    row = JS[JS.index("function reminderItem(") :]
    assert 'row.className = "entry-meta";' in row


def test_a_snooze_has_an_undo_that_may_restore_a_past_time(client):
    """Undo of a snooze puts back the old time, usually already past (an
    overdue reminder is the one snoozed), so `restore` skips the past-date rule."""
    from datetime import timedelta

    soon = (SUITE_NOW + timedelta(hours=1)).isoformat()
    made = client.post("/reminders", json={"text": "x", "due_at": soon}).json()
    past = (SUITE_NOW - timedelta(days=1)).isoformat()
    assert client.put(f"/reminders/{made['id']}", json={"due_at": past}).status_code == 422
    restored = client.put(f"/reminders/{made['id']}", json={"due_at": past, "restore": True})
    assert restored.status_code == 200
    assert restored.json()["due_at"][:10] == past[:10]


def test_the_snooze_function_pushes_an_undo():
    """A snooze picked on a row, run through the row's own two lines into the lazy file's function: the PUT, the step on
    the undo stack, and the toast's Undo putting the old time and state back."""
    source = "\n".join([function("shell-reminders.js", "late"), function("shell-reminders.js", "snooze"),
                        function("reminder-edit.js", "snoozeReminderTo")])
    seen = run(source, """
    const puts = [], steps = [], toasts = [], scripts = [];
    const reminder = { id: 4, due_at: "2026-01-02T09:00:00.000Z", done: false };
    const lazyScript = async (path) => scripts.push(path);
    const apiJson = async (url, init) => puts.push([url.split("?")[0], JSON.parse(init.body)]);
    const loadReminders = () => {}, reminderDueText = () => "then", settleUndoFromToast = () => {};
    const pushUndo = (label, undo, redo) => { steps.push(label); return { undo, redo }; };
    const toast = () => {}, toastAction = (text, label, press) => toasts.push([text, label, press]);
    """, """
    await snooze(() => new Date("2026-01-03T09:00:00.000Z"));
    await toasts[0][2]();
    return [scripts, puts, steps, toasts.map(([text, label]) => [text, label])];
    """)
    scripts, puts, steps, toasts = seen
    assert scripts == ["/js/reminder-edit.js"]
    assert puts == [
        ["/reminders/4", {"due_at": "2026-01-03T09:00:00.000Z", "done": False, "snoozed": True, "restore": True}],
        ["/reminders/4", {"due_at": "2026-01-02T09:00:00.000Z", "done": False, "restore": True}],
    ]
    assert steps == ["Snoozed a reminder"]
    assert toasts == [["Snoozed to then.", "Undo"]]
