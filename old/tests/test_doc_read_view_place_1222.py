"""Read view answers the outline, the trail and a heading picked by name (bug hunt, 2026-12-22).

In Read a click on an Outline row, on the trail's "Top", on a heading in the Library's contents or on a search
hit moved the hidden editor: nothing happened on screen, and the mark never left the section the editor was in.
A phone opens documents in Read. Leaving Read also dropped the place read to.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR, documents_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

#: A page of blocks 200px tall in a 300px pane, with the title's two lines put on top (`docPreviewLineShift`).
PAGE = """
let docView = "rendered", currentDoc = { id: 1 }, docPreviewLineShift = 2;
const marks = [], moves = [];
const markDocOutline = (line) => marks.push(line), scheduleDocOutlineSpy = () => marks.push("spy"), afterFrames = (fn) => fn();
const preview = { max: 500, y: 0, get scrollTop() { return this.y; }, set scrollTop(v) { this.y = Math.max(0, Math.min(this.max, v)); },
  getBoundingClientRect: () => ({ top: 100 }), children: [] };
const block = (line, at, drawn = true) => preview.children.push({ dataset: { srcLine: String(line + 2) },
  getClientRects: () => (drawn ? [1] : []), getBoundingClientRect: () => ({ top: drawn ? 100 + at - preview.y : 0 }) });
block(0, 0); block(4, 200); block(8, 400); block(10, 0, false); block(12, 600);
const $ = () => preview;
const docCmView = { state: { doc: { lines: 14, line: (n) => ({ from: n }) } }, dispatch: ({ effects }) => moves.push(effects) };
const window = { CM6: { view: { EditorView: { scrollIntoView: (at) => at } } } };
const renderDocCrumbs = {}, renderMarkdown = {};
"""


def _run(body: str):
    text = (JS_DIR / "documents-outline.js").read_text(encoding="utf-8")
    start = text.index("  renderDocCrumbs.read = {")
    read = text[start : text.index("\n  };\n", start) + 5]
    script = f"{PAGE}\n{read}\nconst read = renderDocCrumbs.read;\nconst out = (() => {{ {body} }})();\nconsole.log(JSON.stringify(out));"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_a_heading_asked_for_in_read_scrolls_the_page_and_is_marked():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    assert _run("read.go(4); return [preview.y, read.line(), marks];") == [188, 4, [4]]


def test_the_last_section_is_marked_though_it_cannot_reach_the_top():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    assert _run(
        "read.go(12); const asked = read.line(); preview.scrollTop -= 60; return [preview.y, asked, read.line()];"
    ) == [440, 12, 8]


def test_the_trails_top_goes_to_the_top():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    assert _run("preview.scrollTop = 500; read.go(0); return [preview.y, read.line()];") == [0, 0]


def test_a_block_that_is_not_drawn_is_not_the_place():
    """A mermaid fence is hidden behind its picture and measures as 0, above everything."""
    assert _run("return read.line();") == 0


def test_edit_opens_where_the_page_was_read_to():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    out = _run(
        "read.follow(null); preview.scrollTop = 400; const left = read.moved(); docView = 'live'; read.follow(left); return [left, moves];"
    )
    assert out == [8, [9]]


def test_edit_stays_where_it_was_left_when_the_page_was_not_scrolled():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    out = _run(
        "read.follow(null); const left = read.moved(); docView = 'live'; read.follow(left); return [left, moves];"
    )
    assert out == [None, []]


def test_another_document_takes_no_place_from_the_last_one():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    assert (
        _run(
            "read.follow(null); preview.scrollTop = 400; currentDoc = { id: 2 }; return read.moved();"
        )
        is None
    )


def test_every_jump_and_the_mark_ask_read_view():
    text = documents_text()
    jump = text[text.index("function jumpToDocLine(") :][:200]
    where = text[text.index("function docWhereLine(") :][:200]
    assert 'if (docView === "rendered") return renderDocCrumbs.read.go(lineIndex);' in jump
    assert 'if (docView === "rendered") return renderDocCrumbs.read.line();' in where
    assert 'if (docView === "rendered") scheduleDocOutlineSpy();' in text, (
        "scrolling the page moves the mark"
    )
    picker = text[text.index("function docGoToHeading(") :][:1600]
    assert "setDocView(" not in picker, "Go to a heading keeps the view it was asked from"
