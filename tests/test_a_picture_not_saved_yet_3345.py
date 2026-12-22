"""Source text: the functions are lifted out of the page's scripts and run in node, as no browser runs in this suite.

A picture waiting for its note is a picture in the editor, and a box that is full says what it left out.

L-general-3345: `![shot.png](staged:ab12)` was on screen as words until the note was saved.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def _node(code: str):
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout.strip().splitlines()[-1])


def _cut(name: str, start: str, end: str) -> str:
    source = (JS_DIR / name).read_text(encoding="utf-8")
    at = source.index(start)
    return source[at : source.index(end, at) + len(end)]


def test_a_staged_picture_is_drawn_and_is_one_step_for_the_caret():
    code = (
        'const window = { location: new URL("http://here/") }, held = { "staged:a": {} }, captureStagedImages = [1];'
        "const stagedImageByUrl = (url) => held[url], docStr = (doc) => doc;"
        "const Decoration = { none: [], set: (all) => all, replace: () => ({ range: (from, to) => [from, to] }) };"
        + _cut("documents-cm.js", "  const sameOrigin = ", "\n  };")
        + _cut("documents-cm.js", "  const stagedAtoms = ", "\n  };")
        + 'const text = "Hi ![shot.png](staged:a) and ![gone](staged:b) and ![x](/media/x.png)";'
        "console.log(JSON.stringify([sameOrigin('staged:a'), sameOrigin('staged:b'), stagedAtoms(Decoration, text)]));"
    )
    drawn, unknown, atoms = _node(code)
    assert drawn == "staged:a", "this tab holds its bytes"
    assert unknown is None, "one whose bytes are not back stays words"
    assert atoms == [[3, 24]], "only the picture on screen moves and deletes as one"


def test_the_caret_on_its_line_does_not_bring_the_address_back():
    source = (JS_DIR / "documents-cm.js").read_text(encoding="utf-8")
    assert '!src.startsWith("staged:") && c.widgetRevealed(node.from, node.to)' in source
    assert "if (pictureRevealed(c, src, node))" in source
    assert "EditorView.atomicRanges.of((view) => stagedAtoms(" in source


@pytest.mark.parametrize(
    ("name", "start", "call", "left", "limit"),
    [
        ("chat-attach.js", "async function attachImageFiles(", "attachImageFiles", "attachedImages", 4),
        ("chat-docs.js", "async function importChatDocuments(", "importChatDocuments", "attachedDocuments", 3),
    ],
)
def test_a_message_that_is_full_names_the_files_it_left_out(name, start, call, left, limit):
    code = (
        "const said = []; const toast = (words, kind) => said.push([words, kind]);"
        f"let attachedImages = [], attachedDocuments = []; const MAX_CHAT_DOCUMENTS = 3; {left} = Array({limit}).fill({{}});"
        "const renderImageAttachments = () => {}, renderDocumentAttachments = () => {};"
        "const ensureModule = async () => false, onSurface = () => {}, heldFilesKeep = null, announce = () => {}, nounCount = () => '';"
        + _cut(name, start, "\n}\n")
        + f"{call}([{{ name: 'late.png' }}]).then(() => console.log(JSON.stringify([said, {left}.length])));"
    )
    said, count = _node(code)
    assert count == limit
    assert len(said) == 1 and "“late.png”" in said[0][0] and said[0][1] == "info"
