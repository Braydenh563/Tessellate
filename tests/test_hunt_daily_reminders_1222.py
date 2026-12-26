"""Source text: the reminder scripts run in no browser under pytest. The edit form keeps what was typed (bug hunt, 2026-12-22)."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text
from tests._js_run import function, run

ROOT = Path(__file__).resolve().parents[1]

SHELL = frontend_text("shell-reminders.js")
EDIT = frontend_text("reminder-edit.js")


def test_the_row_being_edited_is_not_rebuilt_by_the_clock():
    """Its signature held `relativeWhen`, so the form was made again every minute with the saved words."""
    assert 'const sig = editingReminderId === reminder.id ? "edit" : `${label}|${relativeWhen(' in SHELL


def test_an_open_form_is_given_back_until_save_or_cancel():
    body = EDIT[EDIT.index("function reminderEditForm(") :]
    assert "if (forms.has(reminder.id)) return Object.assign(forms.get(reminder.id), { leave });" in body
    assert body.count("forms.delete(reminder.id)") == 2
    #: Only once the save is kept: a refused one keeps the form.
    assert body.index("await reminderPutUndoably(") < body.index("forms.delete(reminder.id)")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_focus_returns_to_the_very_field():
    """After a redraw the field that was being typed in has the focus, not the first control of its row."""
    stands = """
      const said = [];
      const control = (name) => ({ name, isConnected: true, closest: () => null, focus: () => said.push(name) });
      const field = control("the field"), first = control("the row's first control");
      const row = { dataset: { id: "1" }, querySelector: () => first };
      const box = { contains: () => false, querySelectorAll: () => [row] };
      const document = { body: {}, activeElement: null };
      const $ = () => control("the add box");
    """
    back = "reminderFocusBack(box, { el: field, id: '1', index: 0, tick: false });"
    source = function("shell-reminders.js", "reminderFocusBack")
    assert run(source, stands, f"{back} return said;") == ["the field"]
    #: One the redraw took away falls to its row.
    assert run(source, stands, f"field.isConnected = false; {back} return said;") == ["the row's first control"]


def test_a_tick_that_fails_puts_the_box_back_and_says_so():
    assert ".catch((e) => ((checkbox.checked = reminder.done), toast(e.message, true), false)) === false) return;" in EDIT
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


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_a_half_typed_reminder_outlives_a_reload():
    """The add form lost its words on a reload, where a note and a document keep theirs."""
    source = (ROOT / "frontend/js/reminder-edit.js").read_text(encoding="utf-8")
    at = source.index("  function keepComposeDraft(")
    body = source[at : source.index("\n  }\n", at) + 5]
    script = """
const store = new Map(), leaving = [];
const prefs = { get: (k, f = "") => (store.has(k) ? store.get(k) : f), set: (k, v) => store.set(k, v), remove: (k) => store.delete(k) };
const addEventListener = (type, fn) => leaving.push(fn);
const Event = class {};
const box = (value = "") => ({ value, dispatchEvent() {} });
const $ = () => ({ open: false });
""" + body + """
const typed = [box("call mum"), box("")];
keepComposeDraft(typed);
leaving[0]();
const after = [box(), box()];
keepComposeDraft(after);
const restored = after.map((b) => b.value);
after[0].value = "";
leaving[1]();
console.log(JSON.stringify([restored, store.size]));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == [["call mum", ""], 0]
    assert '"reminder-draft"' in frontend_text("vault-unlock.js").split("const KEPT_TEXT_KEYS = [")[1].split("]")[0]
