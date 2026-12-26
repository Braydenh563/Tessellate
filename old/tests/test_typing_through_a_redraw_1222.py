"""Source text: the functions are lifted out of the page's scripts and run in node, as no browser runs in this suite.

A list redraw (the phone changed another note, a save filed one) rebuilt the open edit form, and the new form
took the caret a moment late: a key pressed in between went nowhere. In the real app on 5,000 notes, one
letter in 36 redraws at 20 ms a key; none in 64 with the form kept.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SCRIPT = """
const noteWindow = {}; let noteFormDirty = true, noteFormDraft = { id: 1, base: "h1" };
const allEntries = [{ id: 1, content_hash: "h1" }], li = { id: "form", querySelector: () => held }, calls = [];
let focusBodyAfterRender = null; const renderEditForm = {};
const scroller = { scrollTop: 40 };
const held = { scrollTop: 7, focus: () => calls.push("focus"), matches: () => true, closest: (q) => (q.includes("data-id") ? li : scroller),
  selectionStart: 3, selectionEnd: 5, setSelectionRange: (...at) => calls.push(at) };
"""


def _run(body: str):
    source = (JS_DIR / "notes-list-view.js").read_text(encoding="utf-8")
    start = source.index("noteWindow.typing = ")
    lifted = source[start : source.index("\n};\n", start) + 4]
    out = subprocess.run(["node", "-e", SCRIPT + lifted + body], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_form_being_typed_in_is_kept_with_its_caret_and_scroll():
    got = _run("""
const kept = noteWindow.typing(held, 1); held.scrollTop = scroller.scrollTop = 0; kept.back();
console.log(JSON.stringify([kept.li.id, calls, held.scrollTop, scroller.scrollTop]));""")
    assert got == ["form", ["focus", [3, 5]], 7, 40]


def test_a_form_with_nothing_typed_or_a_note_changed_since_is_drawn_afresh():
    got = _run("""
const seen = []; const ask = () => { seen.push(noteWindow.typing(held, 1) === null && focusBodyAfterRender === 1); focusBodyAfterRender = null;
};
noteFormDirty = false; ask(); noteFormDirty = true; allEntries[0].content_hash = "h2"; ask();
allEntries[0].content_hash = "h1"; noteFormDraft = null; ask(); noteFormDraft = { id: 2, base: "h1" }; ask();
noteFormDraft = { id: 1, base: "h1" }; seen.push(noteWindow.typing(held, null) === null && noteWindow.typing(null, 1) === null, focusBodyAfterRender);
console.log(JSON.stringify(seen));""")
    assert got == [True, True, True, True, True, None]


def test_the_redraw_puts_the_kept_form_in_and_lets_go_of_it():
    source = (JS_DIR / "notes-list-view.js").read_text(encoding="utf-8")
    draw = source[source.index("function renderEntries(") : source.index("// --- note-list keyboard navigation")]
    assert "typing?.row(entry) ||" in draw
    assert draw.index("typing.back()") < draw.rindex("typing = null;")
