"""Chat at phone width, and what it showed at every width (hunt 2026-12-22).

Found by using a phone-sized window: a chat's own menu shut the list it stood in, a question sent while reading further
up stayed out of sight, and after a reload the person's head was drawn twice beside every question."""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _read(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _node(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr[-600:]
    return json.loads(done.stdout)


def test_what_opened_over_the_chats_list_does_not_shut_it():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    source = _read("sidebar-resize.js")
    wire = re.search(r"^  function wireInPlaceSheetDismissal\(.*?^  \}", source, re.S | re.M).group(0)
    got = _node(f"""const on = {{}}, shut = [];
let layers = [];
const document = {{ addEventListener: (type, run) => (on[type] = run), querySelectorAll: () => layers }};
const layer = (hidden = false, unseen = false) => ({{ matches: () => false, checkVisibility: (how) => !hidden && !(unseen && how?.visibilityProperty) }});
const sheet = {{ contains: (el) => el === "row" }};
{wire}
wireInPlaceSheetDismissal({{ find: () => sheet, close: () => shut.push(1) }});
const escape = () => on.keydown({{ key: "Escape", stopPropagation() {{}} }});
const press = (inLayer) => on.pointerdown({{ target: {{ closest: () => (inLayer ? {{}} : null) }} }});
const count = (run) => (run(), shut.splice(0).length);
const out = [];
layers = [layer()]; out.push(count(escape), count(() => press(true)));
layers = [layer(true)]; out.push(count(escape));
layers = [layer(false, true)]; out.push(count(escape));
layers = []; out.push(count(escape), count(() => press(false)));
console.log(JSON.stringify(out));""")
    #: A shut Settings window keeps its box and is only `visibility: hidden`: it left Escape dead on every phone list.
    want = "[menu open: Escape, a press in it; menu shut: Escape; laid out but unseen: Escape; alone: Escape, a press outside]"
    assert got == [0, 0, 1, 1, 1, 1], want


def test_a_question_asked_while_reading_further_up_is_shown():
    """Read from source: opening a turn touches most of the page, which only a browser runs whole."""
    turn = _read("chat-turn.js")
    follow = turn.index('if (!opts.skipUserBubble && !opts.waited) $("chat-messages").dataset.stuck = "1";')
    assert follow < turn.index('addBubble("user", opts.displayText || question, sentAttachmentCards)')
    assert "waited: true" in _read("chat.js"), "a message that waited its turn must not move the page under the reader"


def test_the_persons_head_is_drawn_once_when_the_faces_come_late():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    mark = re.search(r"^  function userMarkEl\(.*?^  \}", _read("answer-kit.js"), re.S | re.M).group(0)
    got = _node(f"""const late = [];
const document = {{ createElement: () => ({{ kids: [], dataset: {{}}, setAttribute() {{}}, appendChild(k) {{ this.kids.push(k); }}, replaceChildren(...k) {{ this.kids = k; }} }}) }};
const afterCharacters = (run) => late.push(run), nameMark = () => "head", userMarkSeed = () => "a", plainHead = () => {{}};
{mark}
const mark = userMarkEl();
mark.replaceChildren("head"); // `paintUserMarks` got there first, on the same arrival
late.forEach((run) => run());
console.log(JSON.stringify(mark.kids));""")
    assert got == ["head"]


def test_choosing_in_the_documents_list_shows_the_document_on_a_phone():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    source = _read("documents-templates.js")
    shut = source[source.index("  function shutDocListSheet() {") : source.index("  //: **A blank document is not made until")]
    got = _node(f"""let open = true, phone = true, press = null, focused = 0;
const aside = {{ classList: {{ contains: () => open }}, querySelector: () => ({{ click: () => (open = false) }}), contains: () => true, addEventListener: (type, run) => (press = run) }};
const $ = () => aside, window = {{ matchMedia: () => ({{ matches: phone }}) }};
const document = {{ querySelector: () => ({{ setAttribute() {{}}, focus: () => (focused += 1) }}) }};
{shut}
const on = (hit) => {{ open = true; press({{ target: {{ closest: (list) => (list.includes(hit) ? {{}} : null) }} }}); return open; }};
const out = [on(".doc-item-button"), on(".outline-link"), on(".outline-twist"), focused];
phone = false; out.push(on(".doc-item-button"));
console.log(JSON.stringify(out));""")
    assert got == [False, False, True, 2, True], "[a document, a heading, a fold arrow, focus moves; a wider window]"
    for made in ("async function startBlankDocument(fileType = null) {\n    shutDocListSheet();", "startBlankDocument();\n    shutDocListSheet();"):
        assert made in source, "a new document stayed under the list"


def test_a_question_is_edited_in_a_box_as_tall_as_its_words():
    """Read from source: a height is measured, which only a browser does. The box had a row for each line break, so a
    question that wraps to three lines on a phone was edited through two, with the first one cut."""
    edit = _read("chat-edit.js").split("function editAndResend(", 1)[1].split("\nfunction ", 1)[0]
    assert 'box.className = "autogrow";' in edit and 'box.addEventListener("input", () => autoGrow(box));' in edit
    assert "bubble.appendChild(editor);\n  autoGrow(box);" in edit, "measured once it is on the page"
