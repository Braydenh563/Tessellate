"""Source text: the menu, its rules and its reader are run under node from the file's own parts; which boxes
and renderers ask for a mention is markup and wiring, which only the source says (the app run is by script).

The `@` mention on screen (frontend/js/mention.js): its reader is the server's, case for case."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from tests._app_js import frontend_text

CASES = json.loads((Path(__file__).parent / "people_cases.json").read_text(encoding="utf-8"))
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _part(name: str) -> str:
    return frontend_text("mention.js").split(f"// MENTION-{name}-BEGIN")[1].split(f"// MENTION-{name}-END")[0]


def _node(script: str) -> object:
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


@needs_node
def test_the_screen_reads_a_mention_as_the_server_does():
    """`tests/people_cases.json` runs through people.py in test_mentions_1222.py and through the same reader here."""
    got = _node(f"""
{_part("READER")}
const cases = {json.dumps(CASES)};
const book = mentionDirectory(cases.people);
const ref = (p) => (p.contact ? `c${{p.contact}}` : `e${{p.entity}}`);
const whole = book.people;
process.stdout.write(JSON.stringify({{
  written: cases.written.map(([, id]) => book.written(whole.find((p) => p.contact === id))),
  read: cases.read.map(([text]) => book.spans(text).map((s) => [text.slice(s.start, s.end), ref(s.person)])),
}}));
""")
    assert got["written"] == [link for _, _, link in CASES["written"]]
    for (text, want), read in zip(CASES["read"], got["read"], strict=True):
        assert read == want, text


PEOPLE = [
    {"contact": 1, "entity": 11, "name": "Ada Lovelace", "names": ["Ada Lovelace", "Countess"], "detail": "Analyst"},
    {"contact": 2, "entity": None, "name": "Sam Lee", "names": ["Sam Lee"], "detail": "sam@example.org"},
    {"contact": 3, "entity": None, "name": "Sam Lee", "names": ["Sam Lee"], "detail": "The plumber"},
    {"contact": 4, "entity": None, "name": "Zoë Quinn", "names": ["Zoë Quinn"], "detail": ""},
    {"contact": None, "entity": 15, "name": "Priya Shah", "names": ["Priya Shah", "PS"], "detail": "2 notes"},
]


def _found(fragment: str, sealed: list | None = None, question: bool = False) -> dict:
    return _node(f"""
{_part("READER")}{_part("MENU")}
const found = mentionFound({json.dumps(fragment)}, mentionDirectory({json.dumps(PEOPLE)}), {json.dumps(sealed or [])}, {json.dumps(question)});
process.stdout.write(JSON.stringify({{ ...found, contacts: found.contacts.map((p) => p.contact), people: found.people.map((p) => p.entity) }}));
""")


@needs_node
def test_contacts_come_first_then_the_people_only_the_notes_name():
    everyone = _found("")
    assert everyone["contacts"] == [1, 2, 3, 4] and everyone["people"] == [15] and everyone["make"] is None
    assert _found("lov")["contacts"] == [1], "a word inside the name"
    assert _found("countess")["contacts"] == [1], "another name"
    assert _found("zoe")["contacts"] == [4], "an accent is not needed"
    assert _found("ps")["people"] == [15]


@needs_node
@pytest.mark.parametrize(
    ("typed", "make", "start"),
    [
        ("Ada Lovelace", None, 0),  # a contact has exactly that name
        ("ada", "ada", 0),  # Ada Lovelace is the best match; "ada" can still be made below her
        ("Grace Hopper", "Grace Hopper", 0),
        ("Grace Hopper.", "Grace Hopper", 0),  # the full stop ended the sentence
        ("todo", "todo", -1),  # a word nobody has: offered, but Enter stays the writer's
        ("Monday", "Monday", -1),  # "see you @Monday" + Enter made a contact called Monday (audit, 2026-12-22)
    ],
)
def test_a_new_contact_is_offered_unless_one_has_the_name(typed, make, start):
    found = _found(typed)
    assert (found["make"] or {}).get("name") == make
    assert found["start"] == start


@needs_node
def test_a_person_of_the_notes_gets_a_contact_joined_to_them():
    assert _found("Priya Shah")["make"]["joins"]["entity"] == 15


@needs_node
def test_asking_a_question_never_makes_somebody_by_enter():
    assert _found("Grace Hopper", question=True)["start"] == -1


@needs_node
def test_a_private_contacts_name_is_said_not_offered():
    found = _found("Max Private", sealed=[{"contact": 9, "name": "Max Private"}])
    assert found["make"] is None and found["contacts"] == [] and found["hidden"]["contact"] == 9
    assert _found("Max", sealed=[{"contact": 9, "name": "Max Private"}])["hidden"] is None


def _token(text: str) -> object:
    source = frontend_text("editor.js")
    rule = source[source.index("function editorTokenAt(") : source.index("//: **Two or three words are one command**")]
    return _node(f"""
{_part("READER")}{_part("MENU")}
const window = {{ mentionToken: (f) => mentionToken(f, mentionDirectory({json.dumps(PEOPLE)})) }};
const editorSurfaceFor = (box) => box;
{rule}
const text = {json.dumps(text)};
process.stdout.write(JSON.stringify(editorTokenAt({{ value: text, text, selectionStart: text.length, selectionEnd: text.length }}, "@")?.fragment ?? null));
""")


@needs_node
@pytest.mark.parametrize("text", ["@", "met @", "(@", "“@", "**@", "line\n@"])
def test_an_at_sign_that_starts_a_word_opens_the_menu(text):
    assert _token(text) == ""


@needs_node
@pytest.mark.parametrize(
    ("text", "fragment"),
    [("met @Ada Lo", "Ada Lo"), ("@Grace Hopper", "Grace Hopper"), ("@Ludwig van B", "Ludwig van B"), ("@Ana Maria de la Cruz Diaz Ortega", "Ana Maria de la Cruz Diaz Ortega"), ("@O'Neil", "O'Neil")],
)
def test_a_name_of_several_words_keeps_it_open(text, fragment):
    assert _token(text) == fragment


@needs_node
@pytest.mark.parametrize("text", ["a@", "a@b.c", "5 @ noon", "5 @ ", "[@key", "`@", "`x @Ada", "@Ada Lovelace went home", "@Ada, ", "x/@scope", "[[@Ada"])
def test_what_is_not_a_name_is_left_alone(text):
    assert _token(text) is None


#: Boxes that hold code, data or a rule for the AI: "@" is only a character in them. Every other box takes a mention.
WITHOUT = {
    "wb-import-text", "wb-fmt-raw", "currency-rates-text", "custom-css", "ocr-edit-box", "doc-ai-result", "chat-compress-text",
    "persona-prompt", "skill-prompt", "skill-inputs", "guide-body", "guide-examples", "template-body", "pref-profile",
    "doc-replace-find", "doc-replace-with",
}  # fmt: skip


def test_every_written_box_takes_a_mention_or_says_why_not():
    """Source text: a box is known by its markup, and the lists must not drift when one is added."""
    front = Path(__file__).resolve().parents[1] / "frontend"
    pages = [front / "index.html", *sorted((front / "surfaces").glob("*.html"))]
    boxes = {re.search(r'\bid="([^"]+)"', tag)[1]: tag for page in pages for tag in re.findall(r"<textarea[^>]*>", page.read_text(encoding="utf-8"))}
    rule = re.search(r"const NOT_MENTIONS = (.*?);\n", frontend_text("documents-surface.js"), re.S)[1]
    left_out = {name for name, tag in boxes.items() if f"#{name}" in rule or 'spellcheck="false"' in tag or "readonly" in tag}
    assert left_out == WITHOUT
    assert {"entry-content", "chat-input", "quick-note-text", "reminder-magic", "doc-content"} <= set(boxes) - left_out


@pytest.mark.parametrize(
    ("name", "marked"),
    [
        ("surfaces/notes.html", 'id="question" data-autocorrect data-mention'),
        ("surfaces/reminders.html", 'id="reminder-text" data-autocorrect data-mention'),
        ("js/reminder-edit.js", "textInput.dataset.mention"),
        ("js/documents-comments.js", "input.dataset.mention"),
        ("js/tasks-view.js", "title.dataset.mention"),
    ],
)
def test_the_one_line_fields_a_person_writes_in_ask_for_it(name, marked):
    """Source text: the attribute is the whole mechanism; the menu itself is driven in the app."""
    assert marked in (Path(__file__).resolve().parents[1] / "frontend" / name).read_text(encoding="utf-8")


def test_a_mention_is_drawn_wherever_text_is():
    """Source text: the two renderers every surface goes through, and a reminder's own line, ask for the chips."""
    assert "drawMentions(container, text)" in frontend_text("navigation.js")
    assert "drawMentions(element, text)" in frontend_text("notes-list-late.js")
    assert "drawMentions(text)" in frontend_text("shell-reminders.js")


def test_a_boards_plain_words_show_links_as_words():
    """Source text: a topic and a text box with its markdown off drew "[[@Ada Lovelace]]" with its brackets; every
    painter of either asks for the links, and an edit starts from the words as stored, chips or not."""
    node = frontend_text("whiteboard-map-node.js")
    assert node.count("wbTextLinks(") == len(re.findall(r"(?<!function )wbMapInlineText\(", node))
    text = frontend_text("whiteboard-textedit.js")
    assert "contentEl.textContent = raw;\n  wbTextLinks(contentEl);" in text
    assert "contentEl.firstElementChild || contentEl.textContent !==" in text


def test_a_question_shows_its_mentions():
    """Source text: the person's own bubble is plain text, so it asks for the chips itself."""
    assert 'if (role === "user") drawMentions(body);' in frontend_text("chat-turn.js")


def test_the_keys_stay_the_writers_until_a_row_is_lit():
    """Source text: with nobody lit, Up, Home and End moved the highlight onto "New contact" and the next Enter made one."""
    assert 'if (editorMenuState.index < 0 && event.key !== "ArrowDown") return editorCloseMenu();' in frontend_text("editor-selection-bar.js")


def test_undoing_the_text_takes_the_contact_back():
    """Source text: Ctrl+Z took the mention away and left the contact behind; one with anything added to it stays."""
    menu = frontend_text("mention.js")
    assert "unmakeOnUndo(surface, text, async () => {" in menu
    assert "now.updated_at === made.updated_at && !action.undoneAt" in menu


def test_a_row_that_is_no_choice_is_not_an_option():
    """Source text: "Somebody new" was counted among the people by a screen reader."""
    assert 'role: items.length ? "presentation" : "option"' in frontend_text("editor.js")


@needs_node
@pytest.mark.parametrize(("typed", "read", "people", "contacts"), [
    ("Preya", "priya", [15], []),  # a slip of a person's name (L-chat-3247)
    ("Lovelcae", "lovelace", [], [1]),
    ("Preya", "", [], []),  # the server knows no reading of it
    ("Ada", "priya", [], [1]),  # somebody has the name as typed: nothing is asked
])
def test_a_mistyped_name_finds_who_was_meant_and_enter_never_takes_a_guess(typed, read, people, contacts):
    found = _node(f"""
{_part("READER")}{_part("MENU")}
const found = mentionRead({json.dumps(typed)}, mentionDirectory({json.dumps(PEOPLE)}), [], false, () => {json.dumps(read)});
process.stdout.write(JSON.stringify({{ ...found, contacts: found.contacts.map((p) => p.contact), people: found.people.map((p) => p.entity) }}));
""")
    assert (found["people"], found["contacts"]) == (people, contacts)
    assert found["make"]["name"] == typed
    assert found["start"] == (0 if typed == "Ada" else -1)
