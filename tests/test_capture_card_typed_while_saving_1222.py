"""Add a note and Quick note keep what is typed while their save is away (hunt 2026-12-22).

Measured with a 2 s POST: " and later words" typed in the open card after
Ctrl+Enter was in neither the saved note, the card nor its draft. The same
finish handed the focus back to the bar whatever the person was doing by then,
so the rest of a word being typed in the notes search went into a new note.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR
from tests._js_scope import unwrapped

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

CARD = unwrapped((JS_DIR / "capture-card.js").read_text(encoding="utf-8"))
QUICK = unwrapped((JS_DIR / "quick-note.js").read_text(encoding="utf-8"))


def _function(source: str, head: str) -> str:
    start = source.index(head)
    return source[start : source.index("\n}\n", start) + 3]


def _node(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


CARD_STUBS = """
const say = (value) => console.log(JSON.stringify(value));
const noop = () => {}, stored = {};
const prefs = { set: (k, v) => { stored[k] = v; }, remove: (k) => { delete stored[k]; }, get: (k) => stored[k],
  words: (k, v) => (v ? prefs.set(k, v) : prefs.remove(k)) };
const fields = { title: { value: "" }, body: { value: "" }, tags: { value: "" }, save: {}, status: {} };
let items = [""], focused = [], answer = null;
const captureCardField = (name) => fields[name] || null;
const captureCardItems = () => items, fillCaptureItems = (next) => { items = next.length ? next : [""]; };
const document = { activeElement: null, body: { name: "page" }, querySelectorAll: () => [] };
const inCard = { name: "card" }, elsewhere = { name: "search" };
const captureCard = { mode: "note", colour: null, due: null, pictures: [], files: [], made: null, settle: noop, lockSync: noop, lockAsk: () => ({}),
  root: { hidden: false, dataset: {}, contains: (el) => el === inCard },
  host: { closest: () => null, classList: { remove: noop }, querySelector: () => ({ focus: () => focused.push("bar") }) } };
const CAPTURE_DRAFT_KEY = "captureCardDraft", CAPTURE_TASK_LINE = /^\\s*(?:[-*+]\\s+(?:\\[[ xX]\\]\\s+)?)?/;
const captureNeedsWords = { overLimit: () => false }, captureDraftCue = noop, captureCardStatus = noop, focusCaptureCard = () => focused.push("card");
const withTitle = (words, title) => (title ? `# ${title}\\n\\n${words}` : words), ensureModule = async () => true, announceSavedNote = noop, toast = noop;
let posted = null;
const createNoteSafely = (body) => { posted = body.content; return new Promise((ok) => { answer = ok; }); };
const uploadCapturePictures = async () => { for (const p of captureCard.pictures) p.uploaded = "/m"; return "![p](/m)"; };
const discardCaptureStage = () => { captureCard.pictures = []; captureCard.files = []; captureCard.made = null; };
const addCaptureFiles = (files) => { for (const file of files) captureCard.pictures.push({ file, uploaded: "" }); };
const settle = async () => { for (let i = 0; i < 30; i++) await null; };
"""


def _card(steps: str):
    names = ("captureCardDraft", "keepCaptureDraft", "closeCaptureCard", "resetCaptureCard", "captureCardContent", "captureTagList", "captureLinesToItems", "captureItemsToLines")
    parts = [CARD_STUBS, *(_function(CARD, f"function {name}(") for name in names)]
    parts += [_function(CARD, "async function saveCaptureCard("), _function(CARD, "async function finishCaptureSave(")]
    late = re.search(r"^captureCard\.late = .*?^\};\n", CARD, re.M | re.S)
    parts.append(late.group(0) if late else "")
    parts.append("(async () => {" + steps + "})();")
    return _node("\n".join(parts))


def test_words_added_while_the_card_saves_stay_in_it():
    assert _card("""
fields.body.value = "first words"; document.activeElement = inCard;
saveCaptureCard(); await settle(); fields.body.value += " and later words";
answer({ saved: { id: 1 } }); await settle();
say([posted, fields.body.value, captureCard.root.hidden, JSON.parse(stored.captureCardDraft).body]);
""") == ["first words", "and later words", False, "and later words"]


def test_an_item_added_while_a_list_saves_stays_in_it():
    assert _card("""
captureCard.mode = "todo"; items = ["milk", "eggs", ""]; document.activeElement = inCard;
saveCaptureCard(); await settle(); items = ["milk", "eggs", "bread"];
answer({ saved: { id: 1 } }); await settle();
say([posted, items, captureCard.root.hidden]);
""") == ["- [ ] milk\n- [ ] eggs", ["bread"], False]


def test_a_picture_staged_while_the_card_saves_stays_staged():
    assert _card("""
fields.body.value = "first"; captureCard.root.dataset.stage = "1"; addCaptureFiles(["a"]);
saveCaptureCard(); await settle(); addCaptureFiles(["b"]);
answer({ saved: { id: 1 } }); await settle();
say([captureCard.pictures.map((p) => p.file), captureCard.root.hidden]);
""") == [["b"], False]


def test_an_untouched_card_empties_closes_and_hands_the_focus_back():
    assert _card("""
fields.body.value = "first"; fields.title.value = "T"; document.activeElement = inCard;
saveCaptureCard(); await settle(); answer({ saved: { id: 1 } }); await settle();
say([fields.body.value, fields.title.value, captureCard.root.hidden, focused, stored]);
""") == ["", "", True, ["bar"], {}]


def test_a_finished_save_leaves_the_focus_where_it_went():
    assert _card("""
fields.body.value = "first"; document.activeElement = inCard;
saveCaptureCard(); await settle(); document.activeElement = elsewhere;
answer({ saved: { id: 1 } }); await settle(); say([captureCard.root.hidden, focused]);
""") == [True, []]


def test_a_card_opened_again_during_its_save_stays_open_and_empty():
    """The Windows run, 2026-12-27: Save, then the bar pressed for the next note; the finishing save shut the new card."""
    assert _card("""
fields.body.value = "first"; document.activeElement = inCard;
saveCaptureCard(); await settle(); closeCaptureCard(false); captureCard.root.hidden = false; captureCard.reopened = captureCard.saving;
answer({ saved: { id: 1 } }); await settle(); say([captureCard.root.hidden, fields.body.value, focused]);
""") == [False, "", ["card"]]
    assert "captureCard.reopened = captureCard.saving;" in _function(CARD, "function showCaptureCard(")
    assert "returning" not in _function(CARD, "function openCaptureCard("), "a press is never dropped, only the focus handed back"


def test_the_quick_note_keeps_words_typed_while_it_saves():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    script = """
const say = (value) => console.log(JSON.stringify(value)), noop = () => {};
class Event { constructor(type) { this.type = type; } }
let answer = null, closed = 0, stored = null;
const box = { value: "first words", dispatchEvent: () => keepQuickNoteDraft(), setSelectionRange: noop };
const parts = { "quick-note-text": box, "quick-note": { close: () => { closed += 1; } }, "quick-note-save": {}, "quick-note-private": {} };
const $ = (id) => parts[id];
const prefs = { set: (k, v) => { stored = v; }, remove: () => { stored = null; }, words: (k, v) => { stored = v.trim() ? v : null; } }, noteBoxPrivate = () => false, QUICK_NOTE_DRAFT_KEY = "k";
const quickAddClear = noop, quickAddSlots = async () => null, quickNoteStatus = noop, toast = noop, announceSavedNote = noop;
const createNoteSafely = () => new Promise((ok) => { answer = ok; });
createNoteSafely.lock = { ask: () => ({}) };
const quickNoteFiles = { sending: () => ({ items: [], lines: "", names: "", held: { images: [], files: [] } }), remove: noop };
let quickNoteSaving = false;
const settle = async () => { for (let i = 0; i < 30; i++) await null; };
"""
    script += "".join(_function(QUICK, f"function {name}(") for name in ("quickNoteBox", "keepQuickNoteDraft", "clearQuickNote"))
    script += _function(QUICK, "async function saveQuickNote(")
    script += """
(async () => {
  saveQuickNote(); await settle(); box.value += " and later words"; answer({ saved: { id: 1 } }); await settle();
  const late = [box.value, closed, stored];
  saveQuickNote(); await settle(); answer({ saved: { id: 2 } }); await settle();
  say([late, [box.value, closed, stored]]);
})();
"""
    assert _node(script) == [["and later words", 0, "and later words"], ["", 1, None]]
