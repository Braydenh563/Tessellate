"""INBOX 1468: an overdue or repeating-overdue reminder could not be saved.

The edit form sent `due_at` on every Save, so an overdue reminder's own past
time (cut to the minute by the datetime field) hit the past-date rule and came
back 422, and nothing on the page said so. The route accepts the time a
reminder already has, the form leaves an unchanged time out, a refusal is a
toast with the reason (the form stays open), and Save sits one gap under the
fields.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime, timedelta

from tests._app_js import JS_DIR
import pytest
from tests._clock import SUITE_NOW, pin_clock
from tests._js_run import function, run


@pytest.fixture(autouse=True)
def _suite_clock(monkeypatch):
    """Data here is built from SUITE_NOW, and the app reads the same pinned clock."""
    pin_clock(monkeypatch, SUITE_NOW)


def _iso(moment: datetime) -> str:
    return moment.isoformat()


def _overdue(client, **extra) -> dict:
    due = SUITE_NOW - timedelta(days=11)
    body = {"text": "Do my tax return", "due_at": _iso(due), "restore": True, **extra}
    response = client.post("/reminders", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_an_overdue_reminder_saves_with_its_own_past_time(client):
    made = _overdue(client)
    #: The form's field is cut to the minute, so the time sent is not the stored one to the second.
    own = datetime.fromisoformat(made["due_at"]).replace(second=0, microsecond=0)
    response = client.put(f"/reminders/{made['id']}", json={"text": "Do my tax return today", "due_at": _iso(own)})
    assert response.status_code == 200, response.text
    assert response.json()["text"] == "Do my tax return today"


def test_a_repeating_overdue_reminder_saves_with_its_own_past_time(client):
    made = _overdue(client, recurring="weekly")
    own = datetime.fromisoformat(made["due_at"]).replace(second=0, microsecond=0)
    response = client.put(
        f"/reminders/{made['id']}",
        json={"text": "Weekly review", "due_at": _iso(own), "recurring": "weekly", "priority": "high", "alert_minutes": 0},
    )
    assert response.status_code == 200, response.text
    assert response.json()["recurring"] == "weekly"


def test_an_overdue_reminder_saves_with_a_new_future_time(client):
    made = _overdue(client)
    new = SUITE_NOW + timedelta(days=4)
    response = client.put(f"/reminders/{made['id']}", json={"due_at": _iso(new)})
    assert response.status_code == 200
    assert datetime.fromisoformat(response.json()["due_at"]) > SUITE_NOW


def test_a_different_past_time_is_still_refused_with_the_reason(client):
    made = _overdue(client)
    other = datetime.fromisoformat(made["due_at"]) - timedelta(days=3)
    response = client.put(f"/reminders/{made['id']}", json={"due_at": _iso(other)})
    assert response.status_code == 422
    assert "in the past" in response.json()["detail"]


def _form() -> str:
    source = (JS_DIR / "reminder-edit.js").read_text(encoding="utf-8")
    match = re.search(r"^  function reminderEditForm\(reminder, leave = null\) \{.*?^  \}", source, re.S | re.M)
    assert match, "reminderEditForm is gone"
    return match.group(0)


def test_save_leaves_an_unchanged_time_out_of_the_request():
    form = _form()
    assert "toLocalInputValue(reminder.due_at)" in form and "dueInput.value !== " in form
    assert "due_at: new Date(dueInput.value).toISOString()," not in form, "due_at must be sent only when the time changed"


def test_a_refused_save_says_why_and_keeps_the_form_open():
    form = _form()
    save = form[form.index('smallButton("Save"'):form.index('smallButton("Cancel"')]
    assert "catch (error)" in save
    assert "toast(error.message" in save and "true)" in save
    assert "editingReminderId = reminder.id" in save, "a refused save must not drop the form on the next refresh"


def test_the_action_row_sits_one_gap_under_the_fields():
    #: The form is a grid and Save and Cancel are its last row, so the gap is the grid's (2026-12-22).
    form = _form()
    assert 'row.style' not in form and "      row\n    );" in form
    css = (JS_DIR.parent / "css" / "reminders-lazy.css").read_text(encoding="utf-8")
    grid = css[css.index(".reminder-form,\n.reminder-edit {") :]
    assert "gap: var(--space-4) var(--space-3);" in grid[: grid.index("}")]


def test_an_edit_of_a_private_spaces_reminder_is_never_readable_in_the_browser():
    """Security read of 2026-12-27: made from All spaces, it was judged by the space open, and written as the page went."""
    source = (JS_DIR / "reminder-edit.js").read_text(encoding="utf-8")
    kept = source[source.index("  const forms = new Map();") : source.index("  //: A control under its name")]
    got = run(kept, """
    let here = "all", editingReminderId = null; const stored = {}, heard = {}, away = [], api = {}, window = globalThis;
    const spacesCache = [{ id: "shed", is_private: true }, { id: "home" }], activeSpaceId = () => here, toast = () => {}, loadReminders = () => {};
    const prefs = { json: (k, f) => stored[k] ?? f, setJSON: (k, v) => (stored[k] = v), remove: (k) => delete stored[k] };
    const document = { addEventListener: (name, fn) => (heard[name] ||= []).push(fn) }, addEventListener = document.addEventListener;
    const fire = (name) => heard[name].forEach((fn) => fn());
    const typedWords = globalThis.typedWords = (action, words) => action === "away" && away.push(words);
    const open = (reminder) => {
      const box = { type: "text", value: "was" }, form = { box, querySelectorAll: () => [box] };
      forms.set(reminder.id, form); openedAs(form, reminder);
      return box;
    };
    """, """
    open({ id: 1, notice: null }).value = "osprey"; open({ id: 2, notice: { text: "A private reminder" } }).value = "kestrel";
    fire("pagehide"); const said = [JSON.stringify(stored).includes("osprey"), JSON.stringify(stored).includes("kestrel")];
    fire("private-spaces-closed"); said.push(away.length, away[0]["@in"] ?? null, forms.has(2));
    here = "shed"; open({ id: 3, notice: null }).value = "merlin"; fire("spaceleave");
    said.push(away[1]["@in"], JSON.parse(away[1]["@shut-edits"])[3].now);
    Object.assign(api.shutEdits, JSON.parse(away[1]["@shut-edits"])); said.push(open({ id: 3 }).value, Object.keys(api.shutEdits).length);
    fire("typed-words-keep"); said.push(away.length, JSON.stringify(stored).includes("merlin"));
    return said;
    """)
    assert got == [True, False, 1, None, False, "shed", ["merlin"], "merlin", 0, 3, False]


def test_saving_an_edit_shows_an_undo_toast_like_delete_and_snooze():
    """A saved edit was undoable by Ctrl+Z only; it now offers the Undo toast too. The form is built by the shipped code,
    its words changed, Save pressed and then Undo."""
    names = ("buildSelect", "editField", "addAbout", "backToEdit", "repeatSelect", "alertChoice", "reminderKeepChanged", "reminderEditForm", "reminderPutUndoably")
    stands = """
    const made = [], puts = [], steps = [], toasts = [], settled = [];
    const node = (tag) => {
      const n = { tag, dataset: {}, value: "", classList: { add() {}, toggle() {} }, setAttribute() {}, removeAttribute() {}, addEventListener() {},
        focus() {}, querySelector: () => null, querySelectorAll: () => [], append(...kids) { kids.forEach((kid) => n.appendChild(kid)); },
        appendChild(kid) { if (tag === "select" && (kid.selected || n.value === "")) n.value = kid.value; return kid; } };
      made.push(n);
      return n;
    };
    const document = { createElement: node, querySelectorAll: () => [] }, forms = new Map(), setTimeout = () => 0;
    let editingReminderId = 4;
    const openedAs = () => {}, forgetEdit = () => {};
    const smallButton = (label, title, press) => Object.assign(node("button"), { label, press });
    const toLocalInputValue = (value) => String(value).slice(0, 16), reminderTarget = () => null;
    const apiJson = async (url, init) => puts.push([url, JSON.parse(init.body)]), loadReminders = async () => {};
    const pushUndo = (label, undo, redo) => (steps.push(label), { label, undo, redo }), settleUndoFromToast = (a) => settled.push(a.label);
    const toast = () => {}, toastAction = (text, label, press) => toasts.push([text, label, press]);
    const toastName = (text) => `"${text}"`, voiceLine = () => "";
    """
    seen = run("\n".join(function("reminder-edit.js", name) for name in names), stands, """
    reminderEditForm({ id: 4, text: "Water the plants", due_at: "2026-01-02T09:00:00Z" });
    made.find((n) => n.dataset.mention === "").value = "Water the ferns";
    await made.find((n) => n.label === "Save").press();
    const said = toasts.map(([text, label]) => [text, label]);
    await toasts[0][2]();
    return [said, puts, steps, settled];
    """)
    said, puts, steps, settled = seen
    assert said == [['Saved "Water the ferns".', "Undo"]]
    assert [url for url, _ in puts] == ["/reminders/4", "/reminders/4"]
    assert puts[0][1]["text"] == "Water the ferns" and "restore" not in puts[0][1]
    assert puts[1][1]["text"] == "Water the plants" and puts[1][1]["restore"] is True
    assert steps == ["Edited a reminder"] and settled == ["Edited a reminder"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_save_sends_only_what_was_changed_in_the_form():
    """A form opened before another window saved this reminder wrote every field back over that save."""
    assert "reminderKeepChanged(before, after)" in _form()
    keep = re.search(r"  function reminderKeepChanged\(.*?\n  }\n", (JS_DIR / "reminder-edit.js").read_text(encoding="utf-8"), re.S).group(0)
    script = (
        'const before = { text: "Old", priority: "normal", people: [] }, after = { text: "Old", priority: "high", people: [] };\n'
        f"{keep}\nreminderKeepChanged(before, after);\nconsole.log(JSON.stringify([before, after]));"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == [{"priority": "normal"}, {"priority": "high"}]
