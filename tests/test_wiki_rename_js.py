"""Source text: the functions are cut out of their files and run in node; nothing is asserted about their spelling.

The screen's half of the rename and `[[link]]` work (second review of the 1222 links work)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._js_functions import function_spans

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _function(file: str, name: str) -> str:
    """The source of `function name(...)` (or `x = async (...) =>`) as the file writes it."""
    text = (JS / file).read_text(encoding="utf-8")
    for start, end, found in function_spans(text):
        if found == name:
            head = text.rfind("\n", 0, start) + 1
            return text[head : end + 1]
    raise AssertionError(f"{name} is not in {file}")


def _run(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


OFFER = """
const log = [];
const nounCount = (n, one, many) => `${n} ${n === 1 ? one : many || one + "s"}`;
const toast = (message) => { log.push(["toast", message]); };
const toastAction = (message, label) => log.push(["action", message, label]);
const pushWikiRenameUndo = () => {};
"""


def _offer(saved: str, api: str = "async () => ({})") -> list:
    source = "".join(_function("notes-wire.js", name) + "\n" for name in ("wikiLeftAlone", "wikiRenameWords", "offerWikiRename"))
    return _run(
        f"{OFFER}const apiJson = {api};\n{source}\n"
        f"offerWikiRename(1, {saved}).then(() => console.log(JSON.stringify(log)));"
    )


def test_an_ordinary_save_offers_nothing_and_does_not_throw():
    assert _offer("{ id: 1 }") == []
    assert _offer("null") == []


def test_a_failed_preview_says_so_once_and_does_not_throw():
    log = _offer('{ renamed_from: "Old" }', 'async () => { throw new Error("No answer."); }')
    assert log == [["toast", "No answer."]]


def test_locked_with_nothing_readable_says_private_notes_keep_the_old_name():
    log = _offer('{ wiki_rename: { old: "Old", new: "New", notes: 0, locked: true } }')
    assert log == [["toast", "Private notes are locked, so any that write [[Old]] keep the old name."]]


def _picker(extra: str) -> list:
    matches = _function("editor.js", "editorLinkMatches")
    #: Only the note rows: what follows them needs the documents and boards caches.
    head = matches[: matches.index("  // Documents are link targets too")]
    strip = _function("shell-reminders.js", "stripFrontmatter")
    return _run(
        f"""{strip}
const noteNamePlain = (c) => stripFrontmatter(c).split("\\n")[0];
const allEntries = [{{ id: 1, content: "---\\ntype: plan\\n---\\n# Alpha\\n" }}, {{ id: 2, content: "Beta" }}];
const appState = {{ get: () => 2 }};
{extra}
{head}  return notes; }}
console.log(JSON.stringify(editorLinkMatches("").map((row) => row.value)));"""
    )


def test_the_picker_leaves_out_the_note_being_edited_and_reads_names_past_properties():
    assert _picker('const editorMenuState = { textarea: { id: "entry-edit-content" } };') == ["Alpha"]
    assert _picker('const editorMenuState = { textarea: { id: "entry-content" } };') == ["Alpha", "Beta"]


def test_a_link_reads_a_name_past_properties_and_exact_before_prefix():
    source = "".join(_function("notes-list.js", name) + "\n" for name in ("wikiForms", "wikiStem", "resolveWikiTarget"))
    strip = _function("shell-reminders.js", "stripFrontmatter")
    got = _run(
        f"""{strip}
const WIKI_PREFIX_MAX = 300;
const boardEmbedRef = () => null, mapBoardTitled = () => null, loadEmbedDocuments = () => {{}};
const wikiLinkTarget = (name) => name, docs = [];
const allEntries = [
  {{ id: 1, content: "Old ideas" }},
  {{ id: 2, content: "---\\ntype: plan\\n---\\n# Old\\n" }},
];
{source}
console.log(JSON.stringify([resolveWikiTarget("Old")?.entry.id, resolveWikiTarget("Old id")?.entry.id]));"""
    )
    assert got == [2, 1]


def test_a_board_undo_leaves_a_note_that_has_changed_since():
    source = _function("whiteboard-map-notes.js", "wbPutNoteText") + "\n" + _function("whiteboard-map-notes.js", "wbWriteNoteText")
    got = _run(
        f"""const puts = [], said = [];
let text = "See [[New]]";
const toastAction = (m) => said.push(m), toast = (m) => said.push(m);
const apiJson = async (path, opts) => {{
  if (opts) {{ puts.push(JSON.parse(opts.body).content); text = puts.at(-1); }}
  return {{ content: text, content_hash: "h" }};
}};
{source}
(async () => {{
  const stale = await wbWriteNoteText(1, "See [[Old]] before", "See [[Old]] after");
  const fresh = await wbWriteNoteText(1, "plain", "See [[New]]");
  console.log(JSON.stringify([stale, fresh, puts, said.length]));
}})();"""
    )
    assert got == [None, {"was": "See [[New]]", "now": "plain"}, ["plain"], 1]


def _save_card(answer: str) -> list:
    source = _function("whiteboard-map-notes.js", "wbPutNoteText") + "\n" + _function("whiteboard-map-notes.js", "wbSaveCardText")
    return _run(
        f"""const sent = [];
const isEditConflict = (e) => e.status === 409;
const editConflictPrompt = async () => {answer};
const apiJson = async (path, opts) => {{
  const body = JSON.parse(opts.body);
  sent.push(body.base_hash);
  if (body.base_hash !== "new") throw {{ status: 409, detail: {{ current: {{ content: "[[New]]", content_hash: "new" }} }} }};
  return {{ content: body.content }};
}};
{source}
wbSaveCardText({{ content: "[[Old]]", content_hash: "old" }}, 1, "[[Old]] typed")
  .then((done) => console.log(JSON.stringify([done, sent])));"""
    )


def test_a_card_save_sends_the_text_it_opened_on_and_asks_when_it_moved():
    assert _save_card("null") == [{"held": "[[New]]"}, ["old"]]
    assert _save_card('"theirs"') == [{"now": "[[New]]"}, ["old"]]
    assert _save_card('"mine"') == [{"was": "[[New]]", "now": "[[Old]] typed"}, ["old", "new"]]


def _yields(card: str) -> bool:
    """Whether a save's toasts step aside for the buttons of the section the focus is in."""
    source = _function("status.js", "toastYield")
    return _run(
        f"""let on = null;
const rect = (top, height) => ({{ left: 10, right: 380, top, bottom: top + height, width: 370, height }});
const toast = (timer, top, name) => ({{ toastTimer: timer, classList: {{ contains: (c) => c === name }}, getBoundingClientRect: () => rect(top, 50) }});
const box = {{ children: [toast({card}), toast(1, 613, "toast")], contains: () => false, offsetHeight: 160,
  classList: {{ toggle: (name, v) => {{ if (name === "is-yielding") on = v; }}, remove: () => {{ on = false; }} }} }};
const button = {{ checkVisibility: () => true, getBoundingClientRect: () => rect(570, 20) }};
const section = {{ matches: () => false, querySelector: () => null, querySelectorAll: () => [button] }};
const target = {{ closest: (s) => (s === "form, section" ? section : null), getBoundingClientRect: () => rect(1900, 200) }};
const $ = (id) => (id === "toast-box" ? box : null);
const document = {{ body: {{}}, querySelectorAll: () => [] }};
const innerWidth = 390, innerHeight = 844;
{source}
toastYield(target);
console.log(JSON.stringify(on));"""
    )


def test_the_more_card_does_not_fade_the_rename_offer_over_a_chip():
    #: At 390 "+1 more" has no timer, so it counted as a question kept up and a chip under
    #: it faded the whole stack: the chip took the tap meant for "Rename to".
    assert _yields('null, 561, "toast-more"') is False
    assert _yields('null, 561, "toast"') is True  # a question with no timer still steps aside
