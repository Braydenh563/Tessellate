"""L-ui-modernisation-8504: each small preview says what a note holds (`holds`) when the note has no words to show.

The app's own functions, cut from their files and run in node over elements that only keep their words."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from tests import _js_scope
from tests._app_js import JS_DIR
from tests.test_note_pick_preview import _excerpt

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SKETCH = "Cat\n\n![Cat](/media/a.png)"

DOM = r"""
const el = (tag) => ({ tag, className: "", children: [], dataset: {}, style: {}, own: "",
  classList: { add() {}, toggle() {} }, setAttribute() {}, addEventListener() {}, querySelectorAll: () => [],
  set textContent(v) { this.own = String(v); this.children = []; }, get textContent() { return this.own + this.children.map((c) => c.textContent ?? c).join(""); },
  append(...c) { this.children.push(...c); }, appendChild(c) { this.children.push(c); return c; }, replaceChildren(...c) { this.children = c; },
  remove() { this.removed = true; }, get childElementCount() { return this.children.length; } });
const document = { createElement: el, createTextNode: (t) => ({ textContent: t }), body: el("body") };
const said = (node, cls) => (node.className === cls ? [node.textContent] : (node.children || []).flatMap((c) => said(c, cls)));
const tags = (node, tag) => (node.tag === tag ? [node] : (node.children || []).flatMap((c) => tags(c, tag)));
"""


def _source(file: str) -> str:
    return _js_scope.unwrapped((JS_DIR / file).read_text(encoding="utf-8"))


def _grab(file: str, pattern: str) -> str:
    match = re.search(pattern, _source(file), re.S | re.M)
    assert match, f"{pattern} is gone from {file}"
    return match.group(0)


def _fn(file: str, name: str) -> str:
    return _grab(file, rf"^(?:async )?function {name}\(.*?^\}}\n")


def _base() -> str:
    """The note helpers every preview reads with, as the app has them."""
    parts = [
        _grab("notes-list.js", r"^const INLINE_MD =.*?;$"),
        _grab("shell-reminders.js", r"^const wikiLinks = \{.*?^\};\n"),
        _fn("markdown.js", "footnoteMarks"),
        _fn("shell-reminders.js", "stripFrontmatter"),
        _fn("shell-reminders.js", "stripBlockIds"),
        _fn("shell-reminders.js", "previewBlocks"),
        _fn("dashboard-cards.js", "noteSays"),
        _fn("shell-reminders.js", "notePreviewText"),
    ]
    return DOM + "\n".join(parts)


def _pictures() -> str:
    return "\n".join([
        _grab("dashboard-cards.js", r"^firstNoteImage\.mark = .*?;$"),
        _fn("dashboard-cards.js", "firstNoteImage"),
        _fn("dashboard-cards.js", "noteRowImage"),
        _fn("dashboard-cards.js", "noteThumb"),
        "const isRenderableUrl = () => true, isRemoteImage = () => false, mediaSrc = (u) => u;",
    ])


def _node(script: str):
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


@pytest.mark.parametrize(
    "content, title, says",
    [
        (SKETCH, "Cat", False),
        ("![](/media/a.png)", "", False),
        ("Standup\n![[take.m4a]]", "Standup", False),
        ("---\ntype: x\n---\nCat", "Cat", False),
        ("Cat\n\nHe purrs.", "Cat", True),
        ("Shopping\n\n| milk |\n|---|", "Shopping", True),
    ],
)
def test_a_note_says_something_only_past_its_name_and_pictures(content, title, says):
    assert _node(_base() + f"\nconsole.log(noteSays({json.dumps(content)}, {json.dumps(title)}));") is says


def test_the_graph_card_lists_what_the_note_holds():
    script = _base() + "const GC_ENTITY_HELP = 0;\n" + _fn("graph-canvas-card.js", "gcHoverCardFacts") + """
const card = (entry) => Object.fromEntries(gcHoverCardFacts({ id: 1, preview: "Cat" }, entry, (i) => i, (i) => i).facts);
console.log(JSON.stringify([card({ holds: "A sketch" }).Holds, "Holds" in card({})]));
"""
    assert _node(script) == ["A sketch", False]


def _timeline(row: dict) -> dict:
    script = _base() + _fn("navigation-tabs.js", "stripMarkdownPreview") + _fn("timeline.js", "timelineRow") + _grab("timeline.js", r"^timelineRow\.snippet = .*?^\};\n") + f"""
const mapBoardById = () => null, timelineRowMoment = () => null, timelineEvent = {{ facts: () => ({{}}) }};
const row = timelineRow({json.dumps(row)});
console.log(JSON.stringify([row.title, row.snippet]));
"""
    return _node(script)


def test_a_timeline_row_with_no_words_says_what_it_holds():
    note = {"id": 1, "kind": "note"}
    assert _timeline({**note, "preview": SKETCH, "holds": "A sketch"}) == ["Cat", "A sketch"]
    assert _timeline({**note, "preview": "![](/media/a.png)", "holds": "1 picture"}) == ["Untitled note", "1 picture"]
    assert _timeline({**note, "preview": "Standup", "holds": "1 recording"}) == ["Standup", "1 recording"]
    assert _timeline({**note, "preview": "Cat\nHe purrs.", "holds": "A sketch"}) == ["Cat", "He purrs."]
    assert _timeline({**note, "preview": "Cat"}) == ["Cat", ""]


def _found(hit: dict, rows: list) -> str | None:
    script = _base() + _fn("search-kinds.js", "snippetLine") + f"""
const allEntries = {json.dumps(rows)};
const renderInlineMarkdown = (into, text) => (into.textContent = text);
console.log(JSON.stringify(snippetLine({json.dumps(hit)})?.textContent ?? null));
"""
    return _node(script)


def test_a_found_row_with_no_words_says_what_it_holds():
    rows = [{"id": 1, "holds": "A sketch"}]
    hit = {"kind": "note", "id": 1, "title": "Cat"}
    assert _found({**hit, "snippet": SKETCH}, rows) == "A sketch"
    assert _found({**hit, "snippet": "Cat"}, rows) == "A sketch"
    assert _found({**hit, "snippet": "Cat\nHe purrs."}, rows) == "He purrs."
    assert _found({**hit, "snippet": "Cat", "kind": "document"}, rows) is None
    assert _found({**hit, "snippet": "| Item | Grams | | --- | --- | | Tent | 1200 |"}, []) == "Item · Grams · Tent · 1200"


def _widget(entry: dict) -> dict:
    script = _base() + _pictures() + _grab("dashboard-cards.js", r"^noteRowImage\.file = .*?^\};\n") + _grab("dashboard-cards.js", r"^noteSays\.held = .*?;$") + _fn("dashboard-cards.js", "miniEntryList") + _grab("dashboard-cards.js", r"^miniEntryList\.meetingDay = .*?^\};\n") + f"""
const renderInlineMarkdown = (into, text) => (into.textContent = text), safeMdSlice = (text) => ({{ text, truncated: false }});
const fileChip = (name) => {{ const chip = el("chip"); chip.textContent = name; return chip; }};
const dashActionRow = () => {{}}, openEntry = () => {{}}, flashEntry = () => {{}};
const body = el("div");
try {{ miniEntryList(body, [{json.dumps(entry)}], ""); }} catch (error) {{ if (!body.children.length) body.appendChild = () => {{}}; }}
const list = body.children[0] || el("ul");
console.log(JSON.stringify({{ title: said(list, "dash-list-title"), preview: said(list, "dash-list-preview") }}));
"""
    return _node(script)


def test_a_dashboard_row_with_no_words_says_what_it_holds():
    assert _widget({"id": 1, "content": SKETCH, "holds": "A sketch"}) == {"title": ["Cat"], "preview": ["A sketch"]}
    assert _widget({"id": 1, "content": "![](/media/a.png)", "holds": "1 picture"}) == {"title": [], "preview": ["1 picture"]}
    assert _widget({"id": 1, "content": "Cat\nHe purrs.", "holds": "A sketch"})["preview"] == ["He purrs."]
    #: The file chip under the row names the one file already.
    assert _widget({"id": 1, "content": "Scan", "holds": "1 file", "attachments": [{"id": 2, "filename": "a.pdf"}]})["preview"] == []


def _picker(entry: dict) -> dict:
    preview = _source("note-pick-preview.js")
    head = re.search(r"^const NOTE_PICK_LINES.*?^function richPickerNote\(.*?^\}\n", preview, re.S | re.M).group(0)
    script = _base() + _pictures() + head + f"""
const pane = el("div"); pane.dataset.for = "x";
richPickerNote(pane, {{ id: "x", entry: {json.dumps(entry)} }});
console.log(JSON.stringify({{ lines: tags(pane, "p").map((p) => p.textContent), pictures: tags(pane, "img").map((i) => i.src) }}));
"""
    return _node(script)


def test_the_link_picker_says_files_and_recordings_and_lets_a_lone_picture_speak():
    assert _picker({"id": 1, "content": "Standup\n![[take.m4a]]", "holds": "1 recording"}) == {"lines": ["1 recording", "take.m4a"], "pictures": []}
    assert _picker({"id": 1, "content": SKETCH, "holds": "A sketch"}) == {"lines": [], "pictures": ["/media/a.png"]}
    got = _picker({"id": 1, "content": SKETCH, "holds": "A sketch, 1 file"})
    assert got["lines"] == ["A sketch, 1 file"]


def _peek(entry: dict) -> dict:
    script = _base() + _pictures() + _grab("citation-peek.js", r"^const CITATION_PEEK_CONTEXT.*?;$") + "\n" + "".join(
        _fn("citation-peek.js", name) for name in ("citationTitleEnd", "wholeCut", "citationPeekText", "citationPeekNote", "citationPeekHeld", "citationPeekPicture", "openCitationPeek")
    ) + f"""
const noteNamePlain = (content) => String(content).split("\\n")[0];
const plainText = (text) => notePreviewText(text).replace(/\\s+/g, " ").trim();
const clearTimeout = () => {{}}, closeCitationPeek = () => {{}}, scheduleCitationPeekClose = () => {{}};
const citationPeekState = {{}}, allEntries = [], KIND_PEEK = {{ note: ["ph-note"] }};
const checkLines = () => [], evidenceBlock = () => null, citationPeekFacts = () => el("span"), smallButton = () => el("button");
const ensureModule = () => new Promise(() => {{}}), placeHelpPopover = () => {{}};
const link = {{ isConnected: true, setAttribute() {{}} }};
openCitationPeek(link, {{ entry: {json.dumps(entry)}, noteId: 1, number: "", what: "note" }}, {{ pinned: false }});
const panel = citationPeekState.panel;
console.log(JSON.stringify({{ body: said(panel, "citation-peek-body"), pictures: tags(panel, "img").map((i) => i.src) }}));
"""
    return _node(script)


def test_a_link_peek_shows_the_first_picture_and_says_what_the_note_holds():
    assert _peek({"id": 1, "content": SKETCH, "holds": "A sketch"}) == {"body": ["A sketch"], "pictures": ["/media/a.png"]}
    assert _peek({"id": 1, "content": "Cat\nHe purrs."}) == {"body": ["He purrs."], "pictures": []}


def test_the_picker_excerpt_names_an_embed_without_its_mark():
    """A note or board embed has no ending to know it by; its line was "!Offsite", the mark left on the name."""
    assert _excerpt("Planning\n\n![[Offsite]]") == ["Offsite"]
