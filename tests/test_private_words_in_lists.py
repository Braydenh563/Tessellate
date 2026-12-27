"""A private note's words, tags and file name stay in its own row and editor (L-general-464).

Audit c3 and b3 of 2026-12-22: a document offered words that exist only in private notes as completions, and Library
Contents printed a private note's opening words beside a Library that says private notes are never previewed there.
Each surface is run here as the page runs it, on one private note and one ordinary one.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, md_lists_js

NOTES = [
    {
        "id": 1, "is_private": True, "title": "zqxtitle", "content": "# zqxtitle\n\nzqxbody of the letter", "tags": ["zqxtag"],
        "source_path": "Zqxfolder/zqxfile.md", "category": "Personal", "created_at": "2025-06-15T09:00:00Z", "attachments": [],
    },
    {
        "id": 2, "is_private": False, "title": "Bakery plan", "content": "# Bakery plan\n\nflour and yeast", "tags": ["bread"],
        "source_path": "Work/bakery.md", "category": "Work", "created_at": "2024-06-15T09:00:00Z", "attachments": [],
    },
]
#: What every piece below asks the page for, in its plainest form.
PAGE = """
const allEntries = NOTES;
const notePreviewText = (t) => String(t || "").replace(/^#+\\s*/gm, "").trim();
const noteNamePlain = (t) => notePreviewText(t).split("\\n")[0];
const relativeTime = () => "today";
const said = [];
"""


def _lift(file: str, head: str, end: str = "\n}\n") -> str:
    source = (JS_DIR / file).read_text(encoding="utf-8")
    start = source.index(head)
    return source[start : source.index(end, start) + len(end)]


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    full = f"{md_lists_js()}\nconst NOTES = {json.dumps(NOTES)};\n{PAGE}\n{script}"
    return json.loads(subprocess.run([node, "-e", full], capture_output=True, text=True, check=True, timeout=60).stdout)


def test_a_document_is_not_offered_words_only_a_private_note_holds():
    words = _run(
        """
let docCompleteWords = null; const DOC_COMPLETE_MIN = 3; const docText = () => "a letter about bread"; const prefs = { json: (_k, d) => d, get: (_k, d) => d };
"""
        + _lift("documents-complete.js", "function* docVocabularyParts(", "\n  //: The same in the page's idle")
        + "\nconst docCompleteIndexOf = () => {};"
        + "docBuildVocabulary(); console.log(JSON.stringify(docCompleteWords.map(([w]) => w)));"
    )
    assert "yeast" in " ".join(words).lower()
    assert "zqx" not in " ".join(words).lower()


CONTENTS = (
    'let contentsMode = "category"; const mediaSrc = (u) => u; const CONTENTS_DAY = { format: () => "15 Jun" };\n'
    'const CONTENTS_NO_FOLDER = "No folder"; const CONTENTS_VAULT_ROOT = "Vault"; const CONTENTS_NO_TOPIC = "In no topic";\n'
    'let contentsTopics = null; const contentsTopicNames = () => new Map(); const contentsMonthKey = () => "2025-06";\n'
    "const contentsGlyph = (name) => ({ glyph: name }); const noteAnyImage = () => null;\n"
)


def _contents() -> str:
    source = (JS_DIR / "library-contents.js").read_text(encoding="utf-8")
    helpers = source[source.index("const contentsNoteTags") : source.index("function contentsGroups(")] if "const contentsNoteTags" in source else ""
    return (
        CONTENTS
        + _lift("chat-attach.js", "function noteLabel(")
        + _lift("shell-reminders.js", "function clipText(")
        + helpers
        + "".join(_lift("library-contents.js", f"function {name}(") for name in ("contentsGroups", "contentsNoteName", "contentsNoteMark", "contentsNoteFacts", "contentsNoteRow"))
    )


def test_library_contents_names_a_private_note_private_note_in_every_grouping():
    rows = _run(
        """
const document = { createElement: () => ({ setAttribute() {}, addEventListener() {}, appendChild() {} }) };
const contentsTreeItem = (el) => el; const flashEntry = () => {};
const contentsRowBody = (_link, mark, name, facts) => said.push([contentsMode, name, mark?.glyph, ...facts.filter((f) => f !== undefined)]);
"""
        + _contents()
        + """
for (contentsMode of ["category", "tag", "folder", "date", "type"]) {
  const groups = contentsGroups(allEntries);
  for (const [key, list] of groups) for (const entry of list) { said.push([contentsMode, key]); contentsNoteRow(entry); }
}
console.log(JSON.stringify(said));
"""
    )
    text = json.dumps(rows)
    assert "Bakery plan" in text and "bakery.md" in text and "bread" in text
    assert "zqx" not in text.lower(), text
    assert ["category", "Private note", "ph-lock", "today", ""] in rows


def test_the_contents_filter_answers_only_to_what_the_row_shows():
    source = (JS_DIR / "library-contents-more.js").read_text(encoding="utf-8")
    assert "active.filter((entry) => noteLabel(entry, 200).toLowerCase().includes(needle))" in source
    labels = _run(_lift("chat-attach.js", "function noteLabel(") + "console.log(JSON.stringify(allEntries.map((e) => noteLabel(e, 200))));")
    assert labels == ["Private note", "Bakery plan flour and yeast"]


def test_no_picker_or_suggestion_list_answers_to_a_private_notes_words():
    """The siblings: a property's note names, the choose-a-note dialog, the chat's note picker, a board's words for the chat."""
    properties = (JS_DIR / "note-properties.js").read_text(encoding="utf-8")
    names = properties[properties.index('names.id = "prop-note-names"') :][:400]
    assert "!e.is_private" in names
    pick = _lift("library-pick.js", "function pickEntryDialog(", "\n  }\n")
    assert "!e.is_private && (e.content" in pick and 'entry.is_private ? "Private note"' in pick
    chat = (JS_DIR / "chat-picker.js").read_text(encoding="utf-8")
    assert 'search: (entry) => (entry.is_private ? "Private note"' in chat
    board = _lift("whiteboard-map-stamps.js", "function wbAiItemText(", "\n  }\n")
    assert "!e.is_private" in board


def _summary(entries: list[dict], kind: str = "") -> str:
    render = _lift("search.js", "function finderRender(")
    render = render[: render.index("const sameSpace")] + "}\n"
    source = (JS_DIR / "search.js").read_text(encoding="utf-8")
    helper = source[source.index("const finderSealed =") : source.index("async function finderOffer(")] if "const finderSealed =" in source else ""
    script = f"""
const allEntries = {json.dumps(entries)}; const finderKind = {json.dumps(kind)};
const nodes = {{ "finder-summary": {{ textContent: "" }}, "finder-results": {{ replaceChildren() {{}}, parentNode: {{ querySelector: () => null }} }} }};
const document = {{ getElementById: (id) => nodes[id] }};
const finderRenderFilters = () => {{}}; const finderSorted = () => [{{ id: 1 }}]; const finderResultsRole = () => {{}};
const nounCount = (n, word) => `${{n}} ${{word}}`; const finderState = {{ total: 1, corrected: "", notices: [] }};
{helper}{render}finderRender(); console.log(JSON.stringify(nodes["finder-summary"].textContent));
"""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout)


def test_find_anything_says_private_notes_were_left_out_beside_results_too():
    assert _summary(NOTES) == "1 result. Private notes are not searched."
    assert _summary(NOTES[1:]) == "1 result"
    assert _summary(NOTES, "document") == "1 result"


def test_a_boards_layers_row_names_a_private_note_private_note():
    """The layers list and what a screen reader hears of a card: outside the note's own row (L-general-464)."""
    source = (JS_DIR / "whiteboard-bar.js").read_text(encoding="utf-8")
    start = source.index("  function wbCardSpokenName(item) {")
    script = f"""{{
const allEntries = [{{ id: 1, content: "zqxcanary words", is_private: true }}, {{ id: 2, content: "Open words" }}];
const wbIsLinkSketch = () => false; const noteNamePlain = (text) => text;
{source[start : source.index(chr(10) + "  }" + chr(10), start) + 5]}
console.log(JSON.stringify([1, 2, 3].map((id) => wbCardSpokenName({{ entry_id: id }}))));
}}"""
    assert _run(script) == ["Note card: Private note", "Note card: Open words", "Note card"]
