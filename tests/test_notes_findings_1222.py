"""Source text: the browser half runs the shipped functions in node, since the suite has no page to click.

Notes findings of 2026-12-22: the `[[` list after Enter, Capture's keyboard, who links to a note, and the filter box."""

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text, md_lists_js

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _function(file: str, name: str) -> str:
    found = re.search(rf"^(?:async )?function {name}\(.*?^\}}", frontend_text(file), re.S | re.M)
    assert found, f"{name} is gone from {file}"
    return found.group(0)


def _links() -> str:
    """The shape of a note link, which every preview reads."""
    return re.search(r"^const wikiLinks = \{.*?^\};", frontend_text("shell-reminders.js"), re.S | re.M).group(0)


def _node(script: str):
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def _note(client, text, **extra):
    return client.post("/entries", json={"content": text, "defer_filing": True, **extra}).json()["id"]


@needs_node
def test_a_link_written_from_the_list_does_not_open_the_list_again():
    """The editor announces the change while the caret is still at `[[`: that is the app writing, not a person."""
    opened = _node(f"""
let opened = 0;
const editorMenuState = {{ open: false }};
const editorSurfaceKind = () => "codemirror", editorSurfaceFor = () => ({{ id: "entry-content" }}), editorDocIsCode = () => false;
const editorNotifyHost = () => {{}}, editorRefreshMenu = () => {{}};
const editorTokenAt = (box, trigger) => (trigger === "[[" && box.value.slice(0, box.selectionStart).endsWith("[[") ? {{ start: 4, query: "" }} : null);
const editorOpenMenu = () => {{ opened += 1; }};
{_function("editor.js", "editorSplice")}
{_function("editor.js", "editorHandleInput")}
const box = {{ kind: "codemirror", value: "see [[", selectionStart: 6, selectionEnd: 6, focus() {{}},
  setSelectionRange(a, b) {{ this.selectionStart = a; this.selectionEnd = b; }},
  replaceRange(a, b, text) {{ this.value = this.value.slice(0, a) + text + this.value.slice(b); this.fired(); }},
  fired() {{ const at = this.value; this.value = "see [["; editorHandleInput(this); this.value = at; }} }};
editorSplice(box, 6, 6, "Q4 roadmap]]", null);
const during = opened;
box.value = "see [["; box.selectionStart = box.selectionEnd = 6;
editorHandleInput(box, true);
process.stdout.write(JSON.stringify([during, opened]));
""")
    assert opened == [0, 1], "a splice opens nothing, and typing `[[` still does"


@needs_node
@pytest.mark.parametrize(("section", "fine", "expected"), [("capture", True, 1), ("capture", False, 0), ("browse", True, 0)])
def test_pressing_the_capture_tab_puts_the_keyboard_in_the_box(section, fine, expected):
    got = _node(f"""
let focused = 0, click = null, frame = null;
const afterFrames = (fn) => {{ frame = fn; }};
const strip = {{ dataset: {{}}, addEventListener: (type, fn) => {{ if (type === "click") click = fn; }} }};
const document = {{ getElementById: () => strip }};
const window = {{ matchMedia: () => ({{ matches: {json.dumps(fine)} }}) }}, matchMedia = window.matchMedia;
const showNotesSection = () => {{}}, activeNotesSection = () => "{section}", focusCaptureBox = () => {{ focused += 1; }};
{_function("navigation-scroll.js", "initNotesSubtabs")}
initNotesSubtabs();
click({{ target: {{ closest: () => ({{ dataset: {{ section: "{section}" }} }}) }} }});
const during = focused;
frame?.();
process.stdout.write(JSON.stringify([during, focused]));
""")
    #: In the frame after the press, not in it: the focus laid the page out twice (L-general-4818).
    assert got == [0, expected]


def test_a_note_linked_from_another_says_so_once(client):
    """Two connected notes with no words in common read "Nothing points at this note yet"."""
    target, source, other = (_note(client, t) for t in ("Tram tickets", "Weekend in Porto", "Paint for the shed"))
    made = client.post(f"/entries/{source}/links", json={"target_id": target})
    assert made.status_code < 300
    rows = client.get(f"/entries/{target}/references").json()["items"]
    assert [(r["kind"], r["id"], r["label"], r["how"]) for r in rows] == [("note", source, "Weekend in Porto", "links to it")]
    back = client.get(f"/entries/{source}/references").json()["items"]
    assert back == [], "a link points one way"
    counts = client.get("/entries/reference-counts", params={"ids": f"{target},{other}"}).json()["counts"]
    assert counts[str(target)]["note"] == 1


def test_a_linked_note_that_also_names_it_is_one_row_and_a_binned_one_none(client):
    target = _note(client, "Tram tickets")
    source = _note(client, "Bought the tram tickets online")
    client.post(f"/entries/{source}/links", json={"target_id": target})
    rows = client.get(f"/entries/{target}/references").json()["items"]
    assert [(r["id"], r["how"]) for r in rows] == [(source, "links to it")]
    client.delete(f"/entries/{source}")
    rows = client.get(f"/entries/{target}/references").json()["items"]
    assert rows == []


@pytest.mark.parametrize("typed", ["luis", "luís", "LUÍS", '"dom luis"', "ponte cafe"])
def test_the_filter_box_reads_a_word_with_or_without_its_accents(client, typed):
    wanted = _note(client, "Dom Luís I bridge, the ponte by the river", tags=["café"])
    _note(client, "Something else entirely")
    got = client.get("/search", params={"q": typed, "kind": "note", "ids_only": "true"}).json()["ids"]
    assert got == [wanted]


def test_an_accent_typed_finds_the_note_written_without_it_and_minus_drops_both(client):
    plain, accented = _note(client, "Luis called"), _note(client, "Luís called")

    def ids(q):
        return client.get("/search", params={"q": q, "kind": "note", "ids_only": "true"}).json()["ids"]

    assert ids("luís") == [plain, accented]
    assert ids("called -luis") == []


@needs_node
def test_the_rows_fold_accents_as_the_server_does():
    got = _node(f"""
{_function("notes-list.js", "foldText")}
process.stdout.write(JSON.stringify(["Luís Çelik café", "が ก็ 한국"].map(foldText)));
""")
    assert got == ["luis celik cafe", "が ก็ 한국"]


def test_has_task_finds_the_notes_with_a_checkbox(client):
    task = _note(client, "Shed\n\n- [ ] buy paint")
    done = _note(client, "Fence\n\n* [x] order posts")
    _note(client, "No task here, just [ ] a box in a line")

    def ask(q):
        body = client.get("/search", params={"q": q, "kind": "note"}).json()
        return sorted(h["id"] for h in body["hits"]), body["notices"]

    assert ask("has:task") == (sorted([task, done]), [])
    assert ask("has:tasks")[0] == sorted([task, done])
    assert ask("has:zebra")[1][0].startswith("No filter called has:zebra.")


@needs_node
def test_an_operator_the_list_cannot_answer_says_so():
    got = _node(f"""
const NOTE_FLAGS = ["pinned"], allEntries = [], noteSearch = "has:zebra";
const noteEngine = {{ notice: "No filter called has:zebra. Try has:file." }};
const activeCategory = null, favouritesOnly = false;
let engine = ["has:zebra"];
const parseNoteQuery = () => ({{ flags: [], words: [], phrases: [], engine }});
{_function("notes-lazy.js", "noMatchHint")}
const line = {{ dataset: {{}}, textContent: "No notes match your filter." }};
const title = {{ dataset: {{}}, textContent: "" }}, emptyTitle = () => "", emptyButtons = () => {{}};
const box = {{ querySelector: (what) => (what === ".empty-title" ? title : line), querySelectorAll: () => [] }};
noMatchHint(box);
const first = line.textContent;
engine = [];
noMatchHint(box);
process.stdout.write(JSON.stringify([first, line.textContent]));
""")
    assert got == ["No filter called has:zebra. Try has:file.", "No notes match your filter."]


def test_a_purged_notes_tag_leaves_the_learned_defaults(client):
    """It stayed in clear in adapt/capture.json after its only note was deleted for good."""
    from tessellate.core import deps

    def learned():
        return (deps.get_config().data_dir / "adapt" / "capture.json").read_text("utf-8")

    alone = _note(client, "One thing", tags=["purgetag", "sharedtag"], category="Home")
    _note(client, "Another thing", tags=["sharedtag"], category="Home")
    assert "purgetag" in learned()
    client.delete(f"/entries/{alone}")
    assert "purgetag" in learned(), "the bin can still give it back"
    purged = client.delete(f"/entries/{alone}/purge")
    assert purged.status_code < 300
    assert "purgetag" not in learned()
    assert "sharedtag" in learned(), "another note still has it"


@needs_node
def test_explaining_a_note_says_what_it_is_and_only_the_reasons_there_are():
    got = _node(md_lists_js() + f"""
const nounCount = (n, word) => `${{n}} ${{word}}${{n === 1 ? "" : "s"}}`;
const shortDate = () => "3 Jun 2026", noteNamePlain = (text) => text;
{_function("gesture-kit.js", "noteAccount")}
const link = (preview, reason) => ({{ preview, reason }});
process.stdout.write(JSON.stringify([
  noteAccount({{ created_at: "x", category: "Travel", tags: ["porto", "2026"], content: "Trip\\n- [ ] book\\n- [x] pack", links: [link("Tram", "Both name the 28 tram"), link("Budget", null), link("Hotel", "")] }}),
  noteAccount({{ created_at: "x", category: "Uncategorised", tags: [], content: "Trip", links: [] }}),
]));
""")
    assert got[0] == {
        "lead": "Written 3 Jun 2026, in Travel, tagged porto and 2026. 1 of 2 tasks is still open.",
        "head": "It links to 3 notes:",
        "lines": ["“Tram”: Both name the 28 tram.", "“Budget” and “Hotel”, with no reason given."],
    }
    assert got[1] == {"lead": "Written 3 Jun 2026.", "head": "It links to no other notes yet.", "lines": []}


#: What each list hands the inline renderer, with the DOM stubbed to a tree of plain objects.
_DOM = """
const made = () => ({ children: [], classList: { add() {}, toggle() {} }, dataset: {}, style: {}, appendChild(x) { this.children.push(x); },
  append(...x) { this.children.push(...x); }, replaceChildren() { this.children = []; }, addEventListener() {}, setAttribute() {} });
const said = [];
const document = { createElement: made, createTextNode: (t) => t, getElementById: made };
const renderInlineMarkdown = (_el, text) => said.push(text);
const safeMdSlice = (text, n) => ({ text: text.slice(0, n), truncated: text.length > n });
"""


@needs_node
@pytest.mark.parametrize(
    ("content", "title", "rest"),
    [
        ("| Item | Cost |\n| --- | --- |\n| Rope | 12 |", "Item · Cost", "Rope · 12"),
        ("Shed\n\n- [ ] buy paint", "Shed", "buy paint"),
    ],
)
def test_the_dashboard_rows_show_a_table_and_a_task_as_words(content, title, rest):
    source = frontend_text("dashboard-cards.js")
    start = source.index("const raw = entry.is_private")
    body = source[start : source.index("if (heading)", start)]
    body = re.sub(r"const image = .*?(?=\n\s*const flat)", "", body, flags=re.S)
    got = _node(f"""
{_DOM}const stripFrontmatter = (t) => t;
{_links()}
{_function("shell-reminders.js", "stripBlockIds")}
{_function("shell-reminders.js", "previewBlocks")}
const file = null, noteSays = {{ held: () => "" }};
const entry = {{ content: {json.dumps(content)} }};
{body}
process.stdout.write(JSON.stringify([heading, rest]));
""")
    assert got == [title, rest]


@needs_node
@pytest.mark.parametrize(
    ("content", "wanted"),
    [("Kit [x]\n\n- [ ] item one", "Kit [x]"), ("- [ ] item one", "item one"), ("| Item | Cost |\n| --- | --- |", "Item · Cost")],
)
def test_most_used_shows_no_checkbox_or_table_marks(content, wanted):
    got = _node(f"""
{_DOM}const stripFrontmatter = (t) => t;
{_links()}
{_function("shell-reminders.js", "stripBlockIds")}
{_function("shell-reminders.js", "previewBlocks")}
const apiJson = async () => [{{ id: 1, content: {json.dumps(content)}, access_count: 4 }}];
{_function("chat-attach.js", "noteNamePlain")}
{_function("chat-attach.js", "flattenNoteMarkdown")}
const notePreviewText = (t) => t, clipText = (t) => t;
{_function("prefs.js", "nounCount")}
{_function("status-quick.js", "loadMostUsed")}
const list = made();
document.getElementById = () => list;
loadMostUsed().then(() => process.stdout.write(JSON.stringify(list.children.map((li) => li.children[0].textContent))));
""")
    assert got == [wanted]


@pytest.mark.parametrize(
    ("content", "said"),
    [
        ("| Item | Cost |\n| --- | --- |\n| Rope | 12 |", "Item · Cost"),
        ("- [ ] item one\n- [x] two", "item one"),
        ("* buy milk", "buy milk"),
        ("-5 degrees tonight", "-5 degrees tonight"),
        ("a | b", "a | b"),
        ("# Shed", "Shed"),
    ],
)
def test_the_digest_quotes_a_table_or_a_task_as_words(content, said):
    from tessellate.ai.day_digest import _head

    assert _head(content) == said
