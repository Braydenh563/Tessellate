"""One picker, every kind (L-general-3320 to 3324): what a link can point at, what the "/" menu draws, and what the app's
one-thing picker writes. Node over pick-things.js, as in tests/test_together_1222.py."""

from __future__ import annotations

import json
import re
import subprocess

import pytest

from tests._app_js import frontend_text
from tests.test_together_1222 import _things, needs_node

#: A box holding `value` with `from`..`to` selected, the picker answering `picked`, and what each editor call wrote.
_BOX = """
Object.assign(globalThis, { appAddressHash: (t) => (/^#\\/(note|goal)\\/\\d+$/.test(t) ? t : ""), routeEntry: () => null, appAddressLabel: () => "Goal 3" });
const box = (value, from, to) => ({ value, selectionStart: from, selectionEnd: to, focus() {}, setSelectionRange(a, b) { this.selectionStart = a; this.selectionEnd = b; } });
let asked = [];
pickLibraryItemDialog.link = async (message, options) => { asked.push(options); return picked; };
editorSplice = (t, a, b, text, select) => written.push([t.value.slice(0, a) + text + t.value.slice(b), select ? text.slice(select.from, select.to) : null]);
globalThis.editorInsertBlock = (t, text) => written.push(["block", text]);
"""


def _node(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _linked(picked: str, value: str, at: tuple[int, int], card: bool = False):
    return _things(
        f"{_BOX} picked = {picked}; await pickLibraryItemDialog.linkTo(box({json.dumps(value)}, {at[0]}, {at[1]}), {{ card: {json.dumps(card)} }});"
        "console.log(JSON.stringify([written, asked.map((o) => o.query)]));"
    )


@needs_node
@pytest.mark.parametrize(
    ("picked", "text"),
    [
        ('{ kind: "note", id: 1, row: allEntries[0] }', "see [[Launch sync|the plan]] now"),
        ('{ kind: "document", id: 6, row: { id: 6, title: "Q3 plan" } }', "see [[Q3 plan|the plan]] now"),
        ('{ kind: "document", id: 6, row: { id: 6, title: "Q3 | plan" } }', "see [the plan](#/document/6) now"),
        ('{ kind: "board", id: 7, row: { id: 7, type: "board", title: "Wall" } }', "see [[board:7|the plan]] now"),
        ('{ kind: "goal", id: 3, row: { id: 3, title: "Run" } }', "see [the plan](#/goal/3) now"),
        ('{ kind: "contact", id: 2, row: { id: 2, name: "Ada" } }', "see [the plan](#/contact/2) now"),
        ('{ kind: "link", id: 4, row: { id: 4, title: "Guide", url: "https://example.com/a b" } }', "see [the plan](https://example.com/a%20b) now"),
        ('{ kind: "address", id: null, row: { url: "https://example.com", title: "example.com" } }', "see [the plan](https://example.com) now"),
    ],
)
def test_the_link_button_links_the_words_to_anything(picked, text):
    """3321: the button and Ctrl+K pasted `[link text](https://)` to fill in by hand."""
    assert _linked(picked, "see the plan now", (4, 12)) == [[[text, None]], ["the plan"]]


@needs_node
def test_a_typed_address_with_no_words_selects_what_it_says():
    got = _linked('{ kind: "address", id: null, row: { url: "https://example.com/a", title: "example.com/a" } }', "one\n\nthree", (4, 4))
    assert got[0] == [["one\n[example.com/a](<https://example.com/a>)\nthree", "example.com/a"]], "alone on its line it stays a link, not a card"
    assert _linked("null", "see the plan now", (4, 12))[0] == [], "nothing chosen writes nothing"
    assert _linked('{ kind: "link", id: 4, row: { id: 4, title: "Guide", url: "https://e.com" } }', "", (0, 0), card=True)[0] == [["block", "[Guide](https://e.com)"]]


@needs_node
def test_words_that_are_an_address_are_told_from_words_to_look_for():
    got = _things(
        f'{_BOX} console.log(JSON.stringify(["https://a.org/x", "a.org/x?y=1", "me@a.org", "mailto:me@a.org", "#/goal/3", "launch plan", "v1.2 notes", "javascript:alert(1)", ""].map((t) => pickLibraryItemDialog.addressIn(t))));'
    )
    assert got == ["https://a.org/x", "https://a.org/x?y=1", "mailto:me@a.org", "mailto:me@a.org", "#/goal/3", "", "", "", ""]


@needs_node
def test_a_private_contact_is_not_in_the_picker():
    got = _things(
        'globalThis.apiJsonContacts = [{ id: 1, name: "Ada" }, { id: 2, name: "Hidden", is_private: true }, { id: 3, name: "Sealed", locked: true }];'
        'console.log(JSON.stringify((await LIBRARY_PICK_SOURCES.find((s) => s.kind === "contact").read()).map((r) => r.name)));'
    )
    assert got == ["Ada"]


@needs_node
def test_the_slash_menus_sketch_is_drawn_and_kept_as_a_picture():
    """3320: a note's "/" menu had no Sketch."""
    got = _things(
        f'{_BOX} let host; globalThis.authHeaders = () => ({{}}); globalThis.SketchParts = {{ pictureForm: (b) => b }}; globalThis.openSketch = (o) => (host = o.host); globalThis.pushTextUndo = (label) => written.push(label);'
        "await pickLibraryItemDialog.insert(box('ab', 1, 1), 'sketch'); await host.save('blob', 'The [ferns]');"
        "console.log(JSON.stringify(written));"
    )
    assert got == [["a![The ferns](/media/9.png)b", None], "Added a sketch"], "Undo takes it out again"


def test_no_surface_lists_kinds_of_its_own():
    """3322, 3324: the "/" menu's sample flowchart is gone (Diagram opens the builder); a board's Link, comments, replies and citations all
    offer every kind through the one picker."""
    editor = frontend_text("editor.js")
    assert 'id: "flowchart"' not in editor and 'editorInsertThing(t, "sketch")' in editor
    board = frontend_text("whiteboard-comments.js")
    assert "pickLibraryItemDialog.link(" in board and "pickEntryDialog" not in board and "promptDialog(\"Link" not in board
    for name in ("whiteboard-comments.js", "documents-comments.js", "documents-prose-fill.js"):
        assert not re.search(r'sources: \["link", "note"', frontend_text(name)), name


def _function(name: str, file: str = "whiteboard-textedit.js") -> str:
    text = frontend_text(file)
    start = text.index(f"\nfunction {name}(")
    return text[start : text.index("\n}\n", start) + 2]


@needs_node
def test_ctrl_k_in_a_board_box_finds_the_box_the_key_was_pressed_in():
    """Ctrl+B, Ctrl+I and Ctrl+K were dead in a text box: the keys are heard on the layer (L-general-507), and the
    layer, `currentTarget`, has no editor."""
    keys = re.search(r"const WB_TEXT_FORMAT_KEYS = .*", frontend_text("whiteboard-textedit.js"))[0]
    out = _node(
        f"{keys}{_function('wbTextFormatKey')}"
        "const ran = []; globalThis.applyMarkdown = (kind) => ran.push(kind);"
        "const box = { closest: () => box, wbEditorSurface: {} }, plain = { closest: () => null };"
        "const press = (key, target) => wbTextFormatKey({ key, ctrlKey: true, target, currentTarget: {}, preventDefault() {} });"
        "console.log(JSON.stringify([press('k', box), press('b', box), press('k', plain), ran]));"
    )
    assert out == [True, True, False, ["link", "bold"]]


@needs_node
def test_a_dialog_opened_from_a_board_box_leaves_it_open_for_typing():
    """The box ended with the focus, so what was chosen was written into a box nobody saved."""
    out = _node(
        f"{_function('wbHoldEdit', 'whiteboard-undo.js')}"
        "let heard = null; globalThis.document = { addEventListener: (_, fn) => { heard = fn; }, removeEventListener: () => { heard = null; } };"
        "const over = { closest: () => true }, page = { closest: () => null }, box = { dispatchEvent: (e) => { ended += e.type === 'blur' ? 1 : 100; } }; let ended = 0; const hold = (to) => wbHoldEdit(box, { type: 'blur', bubbles: false, relatedTarget: to });"
        "const out = [hold(page), hold(null), hold(over)]; heard({ target: over }); out.push(ended);"
        "heard({ target: box }); out.push(ended, heard === null);"
        "hold(over); heard({ target: page }); out.push(ended, heard === null, wbHoldEdit.finish);"
        "console.log(JSON.stringify(out));"
    )
    assert out == [False, False, True, 0, 0, True, 1, True, None]
    assert "wbHoldEdit.finish?.()" in _function("wbCommitOpenEdit"), "a page that goes saves the box behind the dialog too"
    for file, event in (("whiteboard-items.js", 'on("focusout", function (d, event) {'), ("whiteboard-map-node.js", 'text.on("blur", function (event) {')):
        after = frontend_text(file).split(event, 1)[1]
        assert after.lstrip().startswith("if (wbHoldEdit(this, event)"), file


@needs_node
def test_the_note_card_stays_open_under_a_dialog_it_opened():
    out = _node(
        f"{_function('captureCardCovers', 'capture-card.js')}"
        "const at = { left: 0, right: 9, top: 0, bottom: 9 }; let closed = 0; const closeCaptureCard = () => { closed += 1; };"
        "const captureCard = { root: { hidden: false, getBoundingClientRect: () => at }, host: { contains: () => false } };"
        "const over = (inDialog) => captureCardCovers({ target: { closest: () => inDialog, getBoundingClientRect: () => at } });"
        "over(true); const kept = closed; over(null); console.log(JSON.stringify([kept, closed]));"
    )
    assert out == [0, 1]


@needs_node
@pytest.mark.parametrize(
    ("chosen", "made"),
    [
        ({"kind": "note", "id": 4, "label": "Launch", "row": {}}, [{"parentId": 9, "kind": "note", "text": "", "refId": 4}, None]),
        ({"kind": "goal", "id": 3, "label": "Learn to swim", "row": {}}, [{"parentId": 9, "text": "Learn to swim"}, "goal/3"]),
        ({"kind": "contact", "id": 5, "label": "Sam", "row": {}}, [{"parentId": 9, "text": "Sam"}, "contact/5"]),
    ],
)
def test_a_maps_child_from_the_library_can_be_anything(chosen, made):
    """It listed notes, documents, files and bookmarks only. A kind the map has no node for is a topic that links to it."""
    source = frontend_text("whiteboard-map-record.js")
    start = source.index("async function wbMapAddReference(")
    body = source[start : source.index("\n});", start)] + "\n}"
    assert _node(
        f"""{body}
        let made = null, link = null, asked = null;
        const chosen = {json.dumps(chosen)};
        globalThis.WB_MAP_REFERENCE_KINDS = new Set(["note", "document", "file", "link"]);
        globalThis.pickLibraryItemDialog = Object.assign(async (_, options) => ((asked = options), chosen), {{ address: (one) => `${{one.kind}}/${{one.id}}` }});
        globalThis.wbMapCreateNode = async (body) => ((made = body), {{ id: 1 }});
        globalThis.wbMapSetNodeStyle = async (_, patch) => {{ link = patch.link; }};
        globalThis.wbState = {{ objects: [] }};
        globalThis.wbRefreshMapState = globalThis.wbMapTidyBranch = async () => {{}};
        globalThis.selectWbItem = globalThis.renderWhiteboardNow = globalThis.toast = globalThis.voiceLine = () => {{}};
        wbMapAddReference(9).then(() => console.log(JSON.stringify([asked.all, made, link])));"""
    ) == [True, *made]
