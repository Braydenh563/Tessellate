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
const escape = () => on.keydown({{ key: "Escape", target: {{}}, stopPropagation() {{}} }});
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
    for made in ("async function startBlankDocument(fileType = null, named = \"\") {\n    shutDocListSheet();", "startBlankDocument(null, named);\n    shutDocListSheet();"):
        assert made in source, "a new document stayed under the list"


def test_a_question_is_edited_in_a_box_as_tall_as_its_words():
    """Read from source: a height is measured, which only a browser does. The box had a row for each line break, so a
    question that wraps to three lines on a phone was edited through two, with the first one cut."""
    edit = _read("chat-edit.js").split("function editAndResend(", 1)[1].split("\nfunction ", 1)[0]
    assert 'box.className = "autogrow";' in edit and 'box.addEventListener("input", () => autoGrow(box));' in edit
    assert "bubble.appendChild(editor);\n  autoGrow(box);" in edit, "measured once it is on the page"


def test_undoing_the_delete_of_the_open_chat_opens_it_again():
    """Undo put the chat back in the list and left an empty one on screen, so on a phone nothing seemed to happen."""
    undo = re.search(r"^function chatDeleteUndo\(.*?^\}", _read("chat-attach.js"), re.S | re.M).group(0)
    undo += "\n" + re.search(r"^function chatDeletedUndo\(.*?^\}", _read("chat-undo.js"), re.S | re.M).group(0)
    got = _node(f"""let back = null, chatConv = {{ id: 5, turns: [1] }};
const opened = [], chatQueue = {{}}, document = {{ body: {{ dataset: {{ tab: "chat" }} }} }};
const offerUndo = (name, said, undo) => (back = undo), apiJson = async () => {{}}, loadConversationList = () => {{}};
const openConversation = async (id) => opened.push(id), chatWriteRecord = (name, ...args) => chatDeletedUndo(...args);
{undo}
(async () => {{
  const gone = async (now, tab = "chat", open = 5) => {{
    chatConv = {{ id: open, turns: [1] }}; chatDeleteUndo({{ restore: {{ id: 5, title: "t" }} }});
    chatConv = now; document.body.dataset.tab = tab; await back(); return opened.splice(0);
  }};
  const blank = {{ id: null, turns: [] }};
  console.log(JSON.stringify([await gone(blank), await gone({{ id: 6, turns: [] }}), await gone({{ id: null, turns: [1] }}),
    await gone(blank, "notes"), await gone(blank, "chat", 7)]));
}})();""")
    assert got == [[5], [], [], [], []], "[nothing since; another chat open; one begun; on another page; not the open chat]"


def test_a_notes_card_does_not_slide_under_the_question_it_came_with():
    """Read from source: a margin against a gap. The card gives back the list's wide gap, and a phone's gap is a
    quarter of it, so the bubble lay over the card's second line."""
    css = (JS_DIR.parent / "css" / "answer-foot-lazy.css").read_text(encoding="utf-8")
    phone = css[css.index("  #chat-messages {\n    gap: var(--space-4);") :]
    assert re.search(r"#chat-messages > \.msg-attachments \{\s*margin-block-end: 0;", phone)


def test_escape_clears_a_search_before_it_shuts_the_list():
    """The list shut, the browser emptied the box without an `input`, and every chat looked gone when it opened again.

    Runs the page's own code in node with stubs: no browser runs in this suite."""
    source = _read("sidebar-resize.js")
    wire = re.search(r"^  function wireInPlaceSheetDismissal\(.*?^  \}", source, re.S | re.M).group(0)
    got = _node(f"""const on = {{}}, did = [];
const document = {{ addEventListener: (type, run) => (on[type] = run), querySelectorAll: () => [] }};
{wire}
wireInPlaceSheetDismissal({{ find: () => ({{}}), close: () => did.push("shut") }});
const target = {{ type: "search", value: "kites", dispatchEvent: (event) => did.push(event.type + ":" + target.value) }};
const escape = () => on.keydown({{ key: "Escape", target, stopPropagation() {{}}, preventDefault() {{}} }});
escape(); escape();
console.log(JSON.stringify(did));""")
    assert got == ["input:", "shut"]


def test_a_folder_with_one_chat_is_asked_about_in_the_singular():
    """It read "It holds 1 chat. They stay in your list". Runs the page's own code in node with stubs."""
    ask = re.search(r"^  async function deleteChoice\(.*?^  \}", _read("chat-folders.js"), re.S | re.M).group(0)
    got = _node(f"""const said = [];
const confirmDialog = async (text) => (said.push(text), {{ ok: false }});
const plural = (n, one, many) => `${{n}} ${{n === 1 ? one : many}}`;
{ask}
(async () => {{ await deleteChoice("Trips", 1); await deleteChoice("Trips", 2); console.log(JSON.stringify(said)); }})();""")
    assert "It holds 1 chat. It stays in your list unless you delete it too." in got[0]
    assert "It holds 2 chats. They stay in your list unless you delete them too." in got[1]


def test_skills_stays_in_the_phones_composer_and_its_list_fits():
    """L-ui-modernisation-3105: behind the gear it took four presses and the gear has no word. In the composer, its
    list takes the composer's width (at the button's left edge it ran 49px off a 390 screen)."""
    movers = re.search(r"const movers = \[(.*?)\];", _read("phone-shell.js")).group(1)
    assert "chat-skills" not in movers
    css = (JS_DIR.parent / "css" / "09-editor.css").read_text(encoding="utf-8")
    #: To the end of the phone block after the comment, whatever stands between (a count of characters broke on the next rule).
    start = css.index("/* Skills stays in the composer on a phone")
    phone = css.index("@media (max-width: 599.98px) {", start)
    block = css[phone : css.index("\n}\n", phone)]
    assert ".chat-dock .chat-skills-panel {\n    inset-inline: 0;\n    width: auto;" in block


def test_plan_or_web_left_on_shows_on_the_phones_gear():
    """Read from source: both switches are inside the sheet at that width, and a shut sheet said nothing."""
    css = (JS_DIR.parent / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    assert '#chat-dock-more-btn:has(+ .chat-dock-more-panel :is(#chat-plan, #web-search-toggle)[aria-pressed="true"]),' in css
    assert 'if (!chatDockMoreSheetClose) $("chat-input").focus();' in _read("wiring.js")


def test_shutting_the_web_panel_hands_the_focus_back():
    """Runs the page's own code in node with stubs: on a phone the Web button is inside a shut sheet, and the focus fell to the page."""
    close = re.search(r"^function toggleWebPanel\(force\).*?^\}", _read("web-panel.js"), re.S | re.M).group(0)
    got = _node(f"""const run = (phone, inside) => {{
  const said = [];
  const list = {{ contains: () => false, toggle() {{}}, remove() {{}} }};
  const el = (id, seen) => ({{ id, classList: list, dataset: {{}}, checkVisibility: () => seen, focus: () => said.push(id), contains: () => inside, closest: () => null, setAttribute() {{}} }});
  const all = {{ "web-panel": el("web-panel", true), "web-search-toggle": el("web", !phone), "chat-dock-more-btn": el("gear", true) }};
  const $ = (id) => (all[id] ||= el(id, true));
  const document = {{ activeElement: {{}} }};
  try {{ (new Function("$", "document", "ensureModule", {json.dumps(close)} + "; toggleWebPanel(false);"))($, document, {{}}); }} catch (error) {{ said.push("late " + error.name); }}
  return said.find((word) => !word.startsWith("late")) ?? null;
}};
console.log(JSON.stringify([run(false, true), run(true, true), run(true, false)]));""")
    assert got == ["web", "gear", None]
