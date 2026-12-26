"""Private words are never sent to Atlas from a selection or a menu (L-general-3001).

Measured before: words selected in a private note, document or picture went into the chat box and the readable
transcript through "Ask Atlas about this", and so did a private note's name. The offer is not drawn for what is known
to be private and is refused where it is only known on the click. A chat inside an open private space is sealed with
the space, so there it is offered as before.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _read(name: str) -> str:
    return (JS_DIR / name).read_text(encoding="utf-8")


def _function(name: str, file: str) -> str:
    found = re.search(rf"^(?:\w+\.\w+ = )?(?:async )?function {name}\(.*?^}};?\n", _read(file), re.S | re.M)
    assert found, f"{name} is not in {file}"
    return found.group(0)


PIECES = (
    ("atlasMayRead", "note-cards.js"),
    ("askAtlasAboutThing", "selection-popup.js"),
    ("wordsArePrivate", "selection-popup.js"),
    ("mayAskAbout", "selection-popup.js"),
    ("mayTakeWordsFrom", "selection-popup.js"),
    ("wordsBoxPrivate", "selection-popup.js"),
    ("selectionMenuItems", "selection-popup.js"),
    ("askAboutSelection", "editor-selection-bar.js"),
)

#: Note 1 is private, note 2 is not; `shed` is a private space.
PAGE = """
let space = "home", sent = [], said = [], asked = [], pressed = {}, currentDoc = null, source = {};
const box = { value: "", focus() {}, dispatchEvent() {} };
const spacesCache = [{ id: "home" }, { id: "shed", is_private: true }];
const activeSpaceId = () => space, ensureModule = async () => true, switchTab = async (t) => sent.push(t);
const allEntries = [{ id: 1, is_private: true }, { id: 2, is_private: false }];
const $ = () => box, toast = (m) => said.push(m), confirmDialog = async (m) => { said.push(m); return false; };
const apiJson = async (path) => { asked.push(path);
  if (path === "/entries/9") throw new Error("gone");
  return { is_private: path === "/entries/1" || path.includes("secret") }; };
const noteBoxPrivate = (button) => Boolean(button?.pressed);
const document = { querySelector: (s) => ({ pressed: pressed[s] }), getElementById: () => box, querySelectorAll: () => [] };
const editorSurfaceFor = (el) => el?.surface || null;
const makeMenuItem = (label, title, run) => ({ label, run });
const selectionContextFrom = (t) => ({ text: "words", surfaceId: t.id }), selectionContextSource = () => source;
const attachSelectionContext = (c) => sent.push(c.text);
const Event = class {}, appendSelectionToNote = {};
"""


def _run(script: str):
    code = PAGE + "\n".join(_function(*piece) for piece in PIECES) + "(async () => {" + script + "})();"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout)


@needs_node
def test_a_private_source_is_refused_and_a_readable_one_is_asked():
    got = _run("""
      const out = {};
      for (const [k, from] of Object.entries({ none: null, readable: 2, private: 1, unreadable: 9, known: true, picture: "/media/secret.png", open: "/media/a.png", mixed: [2, 1] }))
        out[k] = await mayAskAbout(from);
      const told = said.length;
      space = "shed"; out.inSpace = await mayAskAbout(1);
      console.log(JSON.stringify({ out, told, toldAfter: said.length }));""")
    assert got["out"] == {"none": True, "readable": True, "private": False, "unreadable": False, "known": False,
                          "picture": False, "open": True, "mixed": False, "inSpace": True}
    assert got["told"] == got["toldAfter"] == 5


@needs_node
def test_nothing_of_a_private_thing_reaches_the_chat_box():
    got = _run("""
      await askAtlasAboutThing("note", "Zanzibar", 1);
      const refused = [box.value, sent.length];
      await askAtlasAboutThing("note", "Lisbon", 2);
      console.log(JSON.stringify({ refused, asked: box.value }));""")
    assert got["refused"] == ["", 0]
    assert "Lisbon" in got["asked"]


@needs_node
@pytest.mark.parametrize(
    ("setup", "box_id", "goes"),
    [
        ("source = { entityKind: 'note', entityId: 1 };", "entry-edit-content", False),
        ("source = { entityKind: 'note', entityId: 2 };", "entry-edit-content", True),
        ("source = { entityKind: 'document', entityId: 1 }; currentDoc = { is_private: true };", "doc-content", False),
        ("source = { entityKind: 'document', entityId: 1 }; currentDoc = { is_private: false };", "doc-content", True),
        ("source = { entityKind: 'note', entityId: null }; pressed['#entry-private'] = true;", "entry-content", False),
        ("source = { entityKind: 'note', entityId: null };", "entry-content", True),
        ("source = { entityKind: 'note', entityId: null }; pressed['#quick-note-private'] = true;", "quick-note-text", False),
        ("""source = { entityKind: 'note', entityId: null }; pressed['[data-cc="private"]'] = true;""", "capture-card-body", False),
    ],
)
def test_a_selection_in_an_editor_goes_only_when_its_words_are_readable(setup, box_id, goes):
    got = _run(f"{setup} await askAboutSelection({{ id: '{box_id}' }}); console.log(JSON.stringify(sent));")
    assert got == (["words"] if goes else [])


def test_every_menu_that_names_a_thing_to_atlas_says_whose_it_is():
    """The callers: gated by what they hold, or passing what the click is checked against."""
    calls = []
    for path in sorted(JS_DIR.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        for call in re.finditer(r"(?<!function )\baskAtlasAbout(?:Thing|Note)\(([^;\n]*)", text):
            gated = re.search(r"\batlasMayRead\(|\.\.\.forAtlas\(entry, \{", text[max(0, call.start() - 500) : call.start()])
            calls.append((path.name, bool(gated) or call.group(1).count(",") > 1))
    assert len(calls) >= 8
    assert [name for name, checked in calls if not checked] == []
    #: The note menu's own gate is that one, by a short name.
    assert "const forAtlas = (entry, row) => (atlasMayRead(entry) ? [row] : []);" in _read("entry-menu.js")


def test_leaving_a_space_drops_the_passage_attached_in_it():
    chat = _read("space-swap.js").split("    chat() {", 1)[1].split("    search() {", 1)[0]
    assert "clearSelectionAttachment()" in chat
