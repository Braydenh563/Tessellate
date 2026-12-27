"""Words added to a note, and a draft saved over the note it carries on, keep what was written to it meanwhile."""

from __future__ import annotations

from tests import _js_run

STANDS = """
globalThis.window = globalThis;
let note = { id: 1, content: "one", content_hash: "h:one" };
const set = (text) => { note = { ...note, content: text, content_hash: "h:" + text }; };
let between = [];
const undo = [], sent = [];
const apiJson = async (path, opts) => {
  if (opts?.method !== "PUT") { const read = { ...note }; const other = between.shift(); if (other) set(other); return read; }
  const body = JSON.parse(opts.body);
  sent.push(body);
  if (body.base_hash && body.base_hash !== note.content_hash && body.content !== note.content)
    throw Object.assign(new Error("409"), { status: 409, detail: { code: "edit_conflict", current: { ...note } } });
  set(body.content);
  return { ...note };
};
const isEditConflict = (error) => error?.detail?.code === "edit_conflict";
const pushEntryPutUndo = (...step) => (undo.push(step), { label: step[1] });
const refreshEntries = async () => {};
let answers = [];
const asked = [];
const editConflictPrompt = async (words) => (asked.push(words), answers.shift());
let draftNoteHash = "h:one";
const box = { value: "mine" };
const $ = () => box;
const versions = [], said = [];
const pushDraftUndo = () => versions.push(box.value);
const rememberDraftVersion = () => {}, updateDraftCount = () => {}, saveDraftLocally = () => {}, setDraftStatus = (text) => said.push(text);
"""


def _append(body: str):
    return _js_run.run(_js_run.function("undo-kit.js", "appendToNote"), STANDS, body)


def test_a_line_written_between_the_read_and_the_save_is_kept():
    got = _append('between = ["one, and theirs"]; await appendToNote(1, "added"); return [note.content, undo[0].slice(2)];')
    assert got[0] == "one, and theirs\n\nadded"
    assert got[1] == [{"content": "one, and theirs"}, {"content": "one, and theirs\n\nadded"}]


def test_a_note_that_never_stops_changing_ends_in_an_error_and_loses_nothing():
    got = _append('between = ["a", "b", "c", "d"]; try { await appendToNote(1, "x"); } catch (e) { return [e.status, note.content, undo.length]; }')
    assert got == [409, "c", 0]


def test_an_empty_note_takes_the_words_without_a_gap():
    assert _append('set(""); await appendToNote(1, "added"); return note.content;') == "added"


def _desk(body: str):
    source = _js_run.function("writing-desk.js", "writeBack") + "\n" + _js_run.function("writing-desk.js", "takeNoteText")
    return _js_run.run(source, STANDS, body)


def test_an_untouched_note_is_written_without_a_question():
    got = _desk('await writeBack(1, { content: "mine" }); return [note.content, asked.length, undo[0][2]];')
    assert got == ["mine", 0, {"content": "one"}]


def test_a_note_edited_since_the_desk_took_it_is_asked_about():
    got = _desk('set("theirs"); answers = [null]; const r = await writeBack(1, { content: "mine" }); return [r, note.content, asked, box.value];')
    assert got == [None, "theirs", [{"noun": "note", "mine": "mine", "theirs": "theirs"}], "mine"]


def test_keep_mine_saves_and_undo_gives_back_the_other_window():
    got = _desk('set("theirs"); answers = ["mine"]; await writeBack(1, { content: "mine" }); return [note.content, undo[0][2]];')
    assert got == ["mine", {"content": "theirs"}]


def test_take_theirs_puts_the_note_in_the_draft_and_saves_over_it_next_time():
    got = _desk('set("theirs"); answers = ["theirs"]; await writeBack(1, { content: "mine" }); return [note.content, box.value, versions, draftNoteHash];')
    assert got == ["theirs", "theirs", ["mine"], "h:theirs"]


def _undo(body: str):
    stands = """
const calls = [], desk = { "draft-thoughts": { value: "" }, "draft-text": { value: "" } };
const $ = (id) => desk[id];
const api = async (path, opts) => calls.push(`${opts.method} ${path}`);
const setDesk = (held = {}) => { $("draft-thoughts").value = held.thoughts || ""; $("draft-text").value = held.draft || ""; };
const saveDraftLocally = () => {}, setDraftStatus = () => {}, refreshEntries = async () => {};
let step, draftNoteId = null;
const offerUndo = (label, said, undo, redo) => (step = { undo, redo }), pushUndo = (label, undo, redo) => (step = { undo, redo });
const held = { thoughts: "idea", draft: "the piece" };
"""
    return _js_run.run(_js_run.function("writing-desk.js", "offerSaveUndo"), stands, body)


def test_undoing_a_save_puts_the_words_back_on_the_desk_and_redo_takes_them_off():
    got = _undo('offerSaveUndo(4, held, "Saved"); await step.undo(); const back = $("draft-text").value; await step.redo(); return [back, $("draft-text").value, calls];')
    assert got == ["the piece", "", ["DELETE /entries/4", "POST /entries/4/restore"]]


def test_undoing_a_save_leaves_a_new_draft_alone():
    got = _undo('offerSaveUndo(4, held, "Saved"); $("draft-text").value = "next"; await step.undo(); await step.redo(); return $("draft-text").value;')
    assert got == "next"


def _clip(body: str):
    stands = """
let note = { content: "after", content_hash: "h1" };
const puts = [], said = [];
const call = async (path, method, sent) => {
  if (method === "GET") return { ok: true, json: async () => ({ ...note }) };
  puts.push(sent);
  note = { content: sent.content, content_hash: "h2" };
  return { ok: true, status: 200 };
};
const status = (text) => said.push(text);
let press;
const button = { addEventListener: (_, run) => (press = run) };
const document = { createElement: () => button, querySelector: () => ({ appendChild() {} }) };
highlightUndo(1, "before", "after");
"""
    return _js_run.run(_js_run.function("clip.js", "highlightUndo"), stands, body)


def test_the_clip_windows_undo_writes_only_over_its_own_text():
    assert _clip("await press(); await press(); return [note.content, puts.map((p) => p.base_hash)];") == ["after", ["h1", "h2"]]
    assert _clip('note.content = "after, and more"; await press(); return [note.content, puts.length, said];') == [
        "after, and more",
        0,
        ["Left as it is: the note was edited since."],
    ]


def _save(body: str):
    stands = """
const boxes = {}, posted = [];
const $ = (id) => (boxes[id] ||= { value: "", textContent: "", classList: { add() {}, remove() {} } });
const setLabel = () => {}, openForDesk = async () => true, refusedShut = async () => false, slot = {}, DESK_LOCKED = "";
let draftNoteId = null, draftFromNote = null, draftSources = [], foldedThoughts = "";
const apiJson = async (path, opts) => {
  posted.push(JSON.parse(opts.body).content);
  await new Promise((r) => setTimeout(r, 20));
  return { id: 7, content: "x", content_hash: "h" };
};
const markDraftComposed = () => {}, clipText = (t) => t, notePreviewText = (t) => t, toast = () => {}, offerSaveUndo = () => {};
const refreshEntries = async () => {}, flashEntry = () => {}, saveDraftLocally = () => ({ draft: $("draft-text").value });
const setDesk = ({ draft = "", noteId = null } = {}) => { $("draft-text").value = draft; draftNoteId = noteId; };
"""
    return _js_run.run(_js_run.function("writing-desk.js", "saveDraftAsNote"), stands, body)


def test_two_presses_file_one_note():
    assert _save('$("draft-text").value = "a"; await Promise.all([saveDraftAsNote(), saveDraftAsNote()]); return posted;') == ["a"]


def test_words_typed_while_the_save_is_away_stay_and_carry_that_note_on():
    got = _save("""$("draft-text").value = "a"; const p = saveDraftAsNote();
setTimeout(() => ($("draft-text").value = "a b"), 5); await p; return [posted, $("draft-text").value, draftNoteId];""")
    assert got == [["a"], "a b", 7]
