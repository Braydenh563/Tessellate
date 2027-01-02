"""Saving an open note: what is typed meanwhile, and a second press (hunt 2026-12-22).

Measured with a 2 s PUT: " typed during save", typed after Ctrl+Enter, went
with the form as it closed; a second Ctrl+Enter sent the note again; and a
form opened on another note before the answer came was closed by it, with its
words. "Take theirs" left the kept copy of mine, which the next redraw put
back in the form over theirs, and the form's old tags, which the next save
sent over theirs.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests._js_run import function

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

STUBS = """
const box = (value) => ({ value, dataset: {} });
const titleInput = box(""), textarea = box("Body"), tagsInput = box("a"), categorySelect = box("Home");
const entry = { id: 1, content: "Body", tags: ["a"], category: "Home", content_hash: "h1" }, parts = { block: "" };
let editing = 1, noteFormDirty = true, noteFormDraft = { mine: 1 }, kept = 1, answer = [], conflict = null;
let refreshing = null, asked = 0;
const confirmDialog = async () => { asked += 1; return true; };
const puts = [], undo = [], drawn = [], focused = [];
const appState = { get: () => editing }, setEditingNote = (id) => { editing = id; };
const commitTag = () => {}, resolveCategoryChoice = async () => categorySelect.value, stripFrontmatter = (t) => t, withTitle = (t) => t;
const fillCategoryOptions = (select, name) => { select.value = name; }, drawCategoryChip = () => {};
const toast = () => {}, offerWikiRename = () => {}, refreshEntries = async () => refreshing, focusNoteRow = (id) => focused.push(id), voiceLine = (a, b) => b;
const pushEntryPutUndo = (...args) => undo.push(args), forgetNoteEditLocally = () => { kept = 0; }, drawTagChips = () => drawn.push(tagsInput.value);
const isEditConflict = (error) => Boolean(error.detail), editConflictPrompt = async () => "theirs", holdNoteEdit = async () => false;
const noteFormParts = (content) => ({ block: "", title: "", body: content });
const api = (path, { body }) => { puts.push(JSON.parse(body)); return new Promise((ok, no) => answer.push({ ok, no })); };
const settle = async () => { for (let i = 0; i < 30; i++) await null; };
function renderEditForm() {}
const li = { isConnected: true }, saveButton = { click: () => {} };
const allEntries = [{ id: 1, content: "Body" }], gone = [], list = { swaps: true, redraw: null };
const swapNoteRows = (id) => list.swaps && Boolean(gone.push(id)), row = { inert: false }, noteRowFor = () => row;
const renderEntries = () => new Promise((done) => { list.redraw = done; }), document = { activeElement: null };
"""


def _node(script: str):
    source = (JS_DIR / "note-edit-panels.js").read_text(encoding="utf-8")
    start = source.index('        "Save your corrections",\n') + len('        "Save your corrections",\n')
    handler = source[start : source.index("        false\n", start)].strip().rstrip(",")
    fields = source.index("    const fields = () =>") if "    const fields = () =>" in source else None
    helpers = source[fields : source.index("\n", fields)] if fields else ""
    take = source.index("    const takeText = (current) => {")
    helpers += "\n" + function("prefs.js", "heldUntil") + "\n" + source[take : source.index("\n    };\n", take) + 8]
    #: The binned-elsewhere question the save asks first (`offerRestore`); without it and the row (`li`) the stub threw and "theirs" was never read.
    binned = source.index("  const BINNED_REFUSAL = ")
    helpers += "\n" + source[binned : source.index("\n  }\n", binned) + 5]
    close = source.index("  async function closeNoteForm() {")
    helpers += "\n" + source[close : source.index("\n  }\n", close) + 5]
    listed = (JS_DIR / "notes-list-late.js").read_text(encoding="utf-8")
    may = listed.index("async function noteFormMayClose(")
    helpers += "\n" + listed[may : listed.index("\n}\n", may) + 3].replace("window.renderEditForm", "renderEditForm")
    for name in ("once", "saved", "pickCategory"):
        head = source.find(f"  renderEditForm.{name} = ")
        if head >= 0:
            helpers += "\n" + source[head : source.index("\n  };\n", head) + 6]
    code = STUBS + helpers + f"\nconst save = {handler};\n(async () => {{{script}}})();"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


SAVED = '{ ok: true, json: async () => ({ content: textarea.sent, content_hash: "h2", tags: ["a"], category: "Home" }) }'


def test_words_typed_while_saving_keep_the_form_open_on_the_saved_text():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _node(
        f"""
  textarea.value = textarea.sent = "Body one"; const saving = save(); await settle();
  textarea.value += " two"; answer[0].ok({SAVED}); await saving;
  const first = [editing, noteFormDirty, kept, entry.content_hash, focused.length];
  const again = save(); await settle(); textarea.sent = textarea.value; answer[1].ok({SAVED}); await again;
  console.log(JSON.stringify([first, puts.map((p) => [p.content, p.base_hash]), editing, noteFormDirty, kept, undo.map((u) => u[2].content)]));
"""
    )
    assert got == [[1, True, 1, "h2", 0], [["Body one", "h1"], ["Body one two", "h2"]], None, False, 0, ["Body", "Body one"]]


def test_a_second_press_sends_nothing_and_another_notes_form_stays():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _node(
        f"""
  textarea.value = textarea.sent = "Body one"; const saving = save(); save(); await settle();
  editing = 2; noteFormDraft = {{ id: 2 }};
  for (const a of answer) a.ok({SAVED}); await saving; await settle();
  console.log(JSON.stringify([puts.length, editing, noteFormDraft, kept, undo.length]));
"""
    )
    assert got == [1, 2, {"id": 2}, 1, 1]


def test_take_theirs_leaves_nothing_of_mine_behind():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _node(
        """
  textarea.value = "Mine"; const saving = save(); await settle();
  answer[0].no({ detail: { current: { content: "Theirs", content_hash: "h9", tags: ["a", "b"], category: "Work" } } }); await saving;
  console.log(JSON.stringify([textarea.value, noteFormDraft, kept, tagsInput.value, drawn, editing, categorySelect.value]));
"""
    )
    assert got == ["Theirs", None, 0, "a, b", ["a, b"], 1, "Work"]


def test_a_saved_form_goes_as_its_answer_comes():
    """It stayed until the list was read again, 197 ms at 5,000 notes, and took words nobody kept.

    Runs the page's own code in node with stubs: no browser runs in this suite."""
    got = _node(
        f"""
  let read; refreshing = new Promise((done) => {{ read = done; }});
  textarea.value = textarea.sent = "Body one"; const saving = save(); await settle(); answer[0].ok({SAVED}); await settle();
  const atOnce = [gone.length, editing, allEntries[0].content]; read(); await saving;
  list.swaps = false; editing = 1; textarea.value = textarea.sent = "Body two"; const again = save(); await settle(); answer[1].ok({SAVED}); await settle();
  const held = row.inert; list.redraw(); await again; await settle();
  console.log(JSON.stringify([atOnce, held, row.inert]));
"""
    )
    assert got == [[1, None, "Body one"], True, False]


def test_a_save_on_its_way_answers_before_the_question():
    """Another note opened right after Ctrl+S asked "Discard your changes?" about words being saved, 12 times in 12."""
    got = _node(
        f"""
  textarea.value = textarea.sent = "Body one"; const saving = save(); await settle();
  let may = null; noteFormMayClose().then((yes) => {{ may = yes; }}); await settle(); const early = [may, asked];
  answer[0].ok({SAVED}); await saving; await settle(); const saved = [may, asked];
  editing = 1; noteFormDirty = true; textarea.value = "Body two"; const failing = save().catch(() => {{}}); await settle();
  noteFormMayClose(); answer[1].no(new Error("no")); await failing; await settle();
  console.log(JSON.stringify([early, saved, asked]));
"""
    )
    assert got == [[None, 0], [True, 0], 1]
