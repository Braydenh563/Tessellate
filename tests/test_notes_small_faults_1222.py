"""Small faults in Notes (audit 1222: a1#11, a1#12, c1#11, c1#15, and accent marking).

The page's own functions are lifted from the scripts and run under node.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import with_pieces

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _fn(file: str, name: str) -> str:
    match = re.search(rf"^(?:async )?function {name}\(.*?^\}}", with_pieces(file), re.M | re.S)
    assert match, f"{name} is gone from {file}"
    return match.group(0)


def _run(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _marks(text: str, terms: list[str]) -> list[str]:
    return _run(f"""
const marks = [], out = [];
const node = (t) => ({{ textContent: t, appendChild(n) {{ if (n.mark) marks.push(n.textContent); out.push(n.textContent); }}, replaceChildren() {{}} }});
const document = {{ createTextNode: (t) => node(t), createElement: () => Object.assign(node(""), {{ mark: true }}) }};
{_fn("notes-list.js", "foldText")}
{_fn("notes-list.js", "highlightInto")}
highlightInto(node(""), {json.dumps(text)}, {json.dumps(terms)});
process.stdout.write(JSON.stringify([marks, out.join("")]));
""")


@pytest.mark.parametrize(
    ("text", "term", "marked"),
    [
        ("Dinner with Luís about it", "luis", "Luís"),
        ("Dinner with Lui\u0301s", "luis", "Lui\u0301s"),
        ("Dinner with Luis", "luís", "Luis"),
        ("Quote $18,500 today", "18500", "18,500"),
        ("Quote $18500 today", "18,500", "18500"),
        ("Total 1,234,567 seen", "1234567", "1,234,567"),
        ("Room 18, floor 5", "18", "18"),
    ],
)
def test_a_match_is_marked_across_accents_and_thousands_commas(text, term, marked):
    marks, whole = _marks(text, [term])
    assert marks == [marked]
    assert whole == text


def _kept(q: str, contents: list[str]) -> list[str]:
    rows = [{"id": i, "content": c, "tags": []} for i, c in enumerate(contents)]
    pieces = "\n".join(
        re.search(rf"^const {name} =.*?;\n", with_pieces("notes-list.js") + with_pieces("notes-list-load.js"), re.M | re.S).group(0)
        for name in ("LIVE_QUERY_RE", "ENGINE_QUERY_RE", "TAG_COUNT_RE", "_noteFolds", "_noteQueryParsed")
    )
    return _run(f"""
let noteSearch = {json.dumps(q)};
const NOTE_FLAGS = [], noteEngine = {{ bodyIds: () => null }}, noteSemanticLoaded = () => false, noteSortName = () => "";
{pieces}
{_fn("notes-list.js", "foldText")}
{_fn("notes-list.js", "parseNoteQuery")}
{_fn("notes-list.js", "noteQueryIsEmpty")}
{_fn("notes-list.js", "matchesTagCount")}
{_fn("notes-list-load.js", "noteFold")}
{_fn("notes-list.js", "matchesSearch")}
process.stdout.write(JSON.stringify({json.dumps(rows)}.filter(matchesSearch).map((e) => e.content)));
""")


NOTES = ["Kitchen quote $18,500", "Invoice 18500 paid", "Dinner with Luís", "Call Luis"]


@pytest.mark.parametrize(
    ("q", "kept"),
    [
        ("18500", NOTES[:2]),
        ("18,500", NOTES[:2]),
        ("$18500", NOTES[:1]),
        ("luis", NOTES[2:]),
        ("Luís", NOTES[2:]),
        ('"with luis"', NOTES[2:3]),
        ("-18500", NOTES[2:]),
    ],
)
def test_the_filter_reads_numbers_and_accents_either_way(q, kept):
    assert _kept(q, NOTES) == kept


@pytest.mark.parametrize(("q", "want"), [("18500", 0), ("18,500", 1), ("luis", 2), ("-luis -18500", None)])
def test_the_server_half_of_the_filter_agrees(client, q, want):
    """A row holds a note's first 300 characters: past them the server's literal match decides."""
    pad = "word " * 80
    ids = [
        client.post("/entries", json={"content": pad + text, "defer_filing": True}).json()["id"]
        for text in ("Quote $18,500", "Invoice 18500", "Dinner with Luís")
    ]
    got = client.get("/search", params={"q": q, "kind": "note", "ids_only": "true"}).json()["ids"]
    expected = {"18500": ids[:2], "18,500": ids[:2], "luis": ids[2:], "-luis -18500": []}[q]
    assert got == expected, (want, got)


def _most_used(entries: list[dict]) -> list[list[str]]:
    links = re.search(r"^const wikiLinks = \{.*?^\};", with_pieces("shell-reminders.js"), re.S | re.M).group(0)
    helpers = links + "\n" + "\n".join(
        _fn(file, name)
        for file, name in (
            ("shell-reminders.js", "stripFrontmatter"),
            ("shell-reminders.js", "stripBlockIds"),
            ("shell-reminders.js", "previewBlocks"),
            ("shell-reminders.js", "clipText"),
            ("chat-attach.js", "flattenNoteMarkdown"),
            ("chat-attach.js", "noteNamePlain"),
            ("prefs.js", "nounCount"),
            ("status-quick.js", "loadMostUsed"),
        )
    )
    return _run(f"""
const rows = [];
const el = () => ({{ textContent: "", title: "", kids: [], append(...n) {{ this.kids.push(...n); }}, addEventListener() {{}},
  replaceChildren() {{}}, classList: {{ toggle() {{}} }}, appendChild(n) {{ rows.push(n); }} }});
const document = {{ getElementById: el, createElement: el }};
const apiJson = async () => ({json.dumps(entries)});
const notePreviewText = (t) => t.replace(/^#{{1,6}}\\s+/, "");
const flashEntry = () => {{}};
{helpers}
loadMostUsed().then(() => process.stdout.write(JSON.stringify(rows.map((li) => [li.kids[0].textContent, li.title]))));
""")


def test_most_used_names_a_note_by_its_title_line_alone():
    rows = _most_used(
        [
            {"id": 1, "content": "# Checklist monster\n- [ ] item one\n- [ ] item two", "access_count": 4},
            {"id": 2, "content": "- [ ] email Sam\n- [x] book crane", "access_count": 1},
            {"id": 3, "content": "![Sketch](/media/a.png)", "access_count": 1},
            {"id": 4, "content": "Bank PIN 4921", "is_private": True, "access_count": 1},
        ]
    )
    assert [r[0] for r in rows] == ["Checklist monster", "email Sam", "Picture", "Private note"]
    assert "4921" not in json.dumps(rows)


#: The two helpers the sheet calls, set on `openEntryHistory` above it.
HISTORY_HELPERS = "\n".join(re.findall(r"^openEntryHistory\.\w+ = .*?^};$", with_pieces("note-history.js"), re.S | re.M))


def _history_texts(current: str, events: list[str]) -> list[str]:
    """Every line of text the History sheet draws for a note with these versions, newest first."""
    items = [{"id": 9 - i, "action": "updated", "content": c, "created_at": "2026-12-01T10:00:00"} for i, c in enumerate(events)]
    return _run(f"""
const all = [];
const el = () => {{ const e = {{ textContent: "", className: "", classList: {{ add() {{}}, remove() {{}}, toggle() {{}} }}, focus() {{}},
  replaceChildren() {{}}, setAttribute() {{}}, append(...n) {{}}, appendChild() {{}}, insertBefore() {{}} }}; all.push(e); return e; }};
const document = {{ createElement: el }}, $ = el;
const apiJson = async () => ({{ items: {json.dumps(items)}, revisions: [] }});
const HISTORY_ACTION_WORDS = {{}}, relativeTime = () => "just now", whenText = () => "", historyActorLabel = () => "";
const notePreviewText = (t) => t, smallButton = el, chipWords = () => {{}}, loadingLine = el, fullEntry = null;
{_fn("note-history.js", "openEntryHistory")}
{HISTORY_HELPERS}
openEntryHistory({{ id: 1, content: {json.dumps(current)}, tags: [] }}).then(() => process.stdout.write(JSON.stringify(all.map((e) => e.textContent))));
""")


def test_history_shows_the_current_text_once():
    texts = _history_texts("third", ["third", "second", "first"])
    assert texts.count("third") == 1
    assert texts.count("second") == 1 and texts.count("first") == 1


def test_a_binned_note_takes_its_chip_off_the_notes_linked_to_it():
    refresh = "\n".join([_fn("notes-list-load.js", "entryListOrder"), _fn("notes-list-load.js", "refreshEntriesNow"), _fn("notes-list.js", "linkNeighbours")])

    def patched(before, server, ids):
        return _run(f"""
{refresh}
const NOTE_CARD_WHOLE = "", REFRESH_ENTRIES_MAX = 200, server = {json.dumps(server)}, asked = [];
let allEntries = {json.dumps(before)}, entriesComplete = true, _entriesLoadGeneration = 1, noteSearch = "";
const noteEngine = {{ body: {{}} }}, notesRailCache = new Map(), referenceCountsCache = new Map(), reminderCountsCache = new Map();
const appState = {{ get: () => null }}, $ = () => null, document = {{ getElementById: () => null }};
const publishNotes = () => {{}}, renderStatusBar = publishNotes, renderSidebar = publishNotes, loadCategories = publishNotes;
const renderEntries = async () => {{}}, fillCategoryOptions = publishNotes, ensureMapChipsFor = publishNotes;
const heldNoteControl = () => null, restoreNoteControl = publishNotes, loadMostUsed = async () => {{}};
async function loadEntries() {{ asked.push("full"); }}
async function api(url) {{
  const ids = url.match(/ids=([\\d,]+)/)[1].split(",").map(Number);
  asked.push(ids);
  return {{ json: async () => server.filter((e) => ids.includes(e.id)), headers: {{ get: () => String(server.length) }} }};
}}
refreshEntriesNow({json.dumps(ids)}).then(() => process.stdout.write(JSON.stringify({{ list: allEntries, asked }})));
""")

    def note(i, links, content=None):
        return {"id": i, "content": content or f"note {i}", "created_at": "2026-12-01", "links": [{"entry_id": n} for n in links]}

    linked = [note(3, []), note(2, [1]), note(1, [2])]
    unlinked = [note(3, []), note(2, [])]
    binned = patched(linked, unlinked, [1])
    assert binned["list"] == unlinked and "full" not in binned["asked"]
    # Undo: the restored note's own links name the neighbour that has none yet.
    restored = patched(unlinked, linked, [1])
    assert restored["list"] == linked and "full" not in restored["asked"]
    # A change that leaves the words alone (a star) asks for the one note.
    starred = [note(3, []), note(2, [1]), {**note(1, [2]), "pinned": True}]
    assert patched(linked, starred, [1])["asked"] == [[1]]
