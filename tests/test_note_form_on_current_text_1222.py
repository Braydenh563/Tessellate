"""The edit form opens on the note as it is now, and kept words never replace newer ones unasked (soak 2026-12-22).

Both seen in the running app. A task ticked in Tasks, then its note edited: the list hears of a write by another part of
the app, another window or the phone up to 15 s late, so the form showed the note from before the tick and its save asked
about "another window"; "Keep mine" there takes the tick back out. And words typed in a note, the app closed, the note
changed on the phone: the kept words came back into the form with the new text's hash, so Save put them over the phone's
without a word.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

PANELS = (JS_DIR / "note-edit-panels.js").read_text(encoding="utf-8")
KEPT = (JS_DIR / "note-edit-kept.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize(
    ("now", "free", "editing", "taken"),
    [
        ({"content_hash": "new", "content": "after"}, True, 1, ["after"]),
        ({"content_hash": "old", "content": "same"}, True, 1, []),
        #: Typed meanwhile, or the form gone to another note, or the server away: the form is left alone.
        ({"content_hash": "new", "content": "after"}, False, 1, []),
        ({"content_hash": "new", "content": "after"}, True, 2, []),
        (None, True, 1, []),
    ],
)
def test_the_form_takes_the_text_written_since_the_list_last_heard(now, free, editing, taken):
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    head = "  renderEditForm.current = "
    start = PANELS.index(head)
    source = PANELS[start : PANELS.index("\n  };\n", start) + 6]
    script = f"""
const now = {json.dumps(now)}, taken = [];
const apiJson = async () => {{ if (!now) throw new Error("gone"); return now; }};
const appState = {{ get: () => {editing} }};
function renderEditForm() {{}}
{source}
renderEditForm.current({{ id: 1, content_hash: "old" }}, () => {json.dumps(free)}, (n) => taken.push(n.content))
  .then(() => console.log(JSON.stringify(taken)));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == taken


def test_every_open_form_without_kept_words_looks_for_newer_text():
    assert "if (!draft) renderEditForm.current(entry, () => !noteFormDirty && li.isConnected, takeText);" in PANELS


def test_kept_words_are_saved_over_the_text_they_were_typed_on():
    fields = re.search(r"const fields = \(\) => \(\{(.*)\}\);", PANELS).group(1)
    assert "base: entry.content_hash" in fields
    assert "if (draft?.base) entry = { ...entry, content_hash: draft.base };" in PANELS
    #: Each place that puts the kept words back into the form carries it.
    rebuilt = re.findall(r"noteFormDraft = \{ id: kept\.id.*\};", KEPT)
    assert len(rebuilt) == 3
    assert all("base: kept.base" in line for line in rebuilt)


def test_a_change_made_in_the_tasks_list_reaches_the_notes_list():
    tasks = (JS_DIR / "tasks-view.js").read_text(encoding="utf-8")
    send = tasks[tasks.index("  async function send(project") :]
    send = send[: send.index("\n  }\n")]
    assert "refreshEntries(notes.map((n) => n.entry_id))" in send
