"""New keeps the words searched for (L-general-3327): "Nothing matches rent", then Create, New category or New space made a
thing with no name, and the words had to be typed again. Node over the makers' own code."""

from __future__ import annotations

import json
import re
import subprocess

import pytest

from tests._app_js import frontend_text
from tests.test_together_1222 import needs_node


def _node(script: str):
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@needs_node
def test_the_words_are_read_from_a_box_on_screen():
    words = re.search(r"listFilter\.words = .*", frontend_text("sheets-selects.js"))[0]
    out = _node(
        f"const listFilter = {{}}; {words}\n"
        "const box = (value, offsetParent = {}) => ({ value, offsetParent });"
        "console.log(JSON.stringify([box(' rent 2027 '), box('rent', null), box('tag:rent'), box('x'.repeat(300)), null].map((b) => listFilter.words(b))));"
    )
    assert out == ["rent 2027", "", "", "x" * 100, ""], "a hidden box is another page's search, and a filter is no name"


#: The Library's makers with each door they open recorded, and the two writing boxes.
_MAKERS = """
const calls = []; const boxes = { 'entry-content': { value: '', dispatchEvent() {} }, 'chat-input': { value: 'a draft', dispatchEvent() {} } };
const $ = (id) => boxes[id]; const document = { querySelector: () => null }; const window = globalThis;
const call = (name) => (...given) => { calls.push([name, ...given]); };
const switchTab = async () => {}, showNotesSection = () => {}, newChatConversation = () => {}, ensureModule = async () => true;
globalThis.createDocument = call('document'); globalThis.openNewMeeting = call('meeting'); globalThis.wbNewUntitledBoard = call('board');
"""


@needs_node
def test_every_maker_in_the_library_takes_the_words():
    text = frontend_text("library-create-skills.js")
    start = text.index("const LIBRARY_CREATE_BY_KIND")
    table = text[start : text.index("\n};\n", start) + 4]
    start_box = re.search(r"listFilter\.start = .*?\n};\n", frontend_text("sheets-selects.js"), re.S)[0]
    out = _node(
        f"{_MAKERS}const listFilter = {{}}; {start_box}{table}(async () => {{ for (const kind of ['note', 'document', 'chat', 'meeting', 'map', 'mindmap', 'board']) await LIBRARY_CREATE_BY_KIND[kind].run('Rent');"
        "console.log(JSON.stringify([calls, boxes['entry-content'].value, boxes['chat-input'].value])); })();"
    )
    assert out[0] == [["document", None, "Rent"], ["meeting", {"title": "Rent"}], ["board", "map", "Rent"], ["board", "map", "Rent"], ["board", "board", "Rent"]]
    assert out[1:] == ["Rent", "a draft"], "a box with words in it keeps them"


@pytest.mark.parametrize(
    ("file", "box"),
    [
        ("spaces-find.js", "listFilter.words(menu._listFilter?.input)"),
        ("categories-panel.js", "openCategoryLook([], listFilter.words(filter))"),
        ("contacts.js", 'listFilter.words($("contacts-search"))'),
        ("library-skills-docs.js", 'listFilter.words($("library-docs-search"))'),
        ("whiteboard-boards.js", 'listFilter.words($("library-boards-search"))'),
        ("library-create-skills.js", 'listFilter.words($("library-search"))'),
    ],
)
def test_each_new_beside_a_search_box_reads_it(file, box):
    assert box in frontend_text(file)
