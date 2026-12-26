"""The caret stays on screen when the document editor gets shorter: a phone's
keyboard opening over the last lines hid the line being typed."""

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

STUB = """
let job = null, onScroll = null, stopped = false;
const sent = [];
const observeSize = (el, j) => { job = j; };
observeSize.stop = () => { stopped = true; };
const box = { clientHeight: 600, scrollTop: 400, addEventListener: (_, fn) => { onScroll = fn; }, removeEventListener() {} };
const view = {
  scrollDOM: box, hasFocus: true, state: { selection: { main: { head: 9 } } },
  lineBlockAt: () => ({ top: 960, bottom: 980 }),
  requestMeasure: (m) => m.read(), dispatch: (t) => sent.push(t),
};
const CM = { view: { ViewPlugin: { define: (make) => make }, EditorView: { scrollIntoView: (pos, o) => [pos, o.y] } } };
const docCmExtensions = {};
const resize = (height) => { box.clientHeight = height; job.write(job.read()); };
"""


def run(body: str):
    text = (JS_DIR / "documents-view.js").read_text(encoding="utf-8")
    start = text.index("docCmExtensions.keepCaret = ")
    code = text[start : text.index("\n});\n", start) + 5]
    script = STUB + code + "\nconst plugin = docCmExtensions.keepCaret(CM)(view); resize(600);\n" + body
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_a_caret_in_view_is_brought_back_when_the_page_gets_shorter():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    assert run("resize(300); console.log(JSON.stringify(sent.map((t) => t.effects)))") == [[9, "nearest"]]


def test_a_caret_scrolled_away_from_is_left_alone():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    assert run("box.scrollTop = 0; onScroll(); resize(300); console.log(JSON.stringify(sent))") == []


def test_an_editor_without_focus_does_not_move():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    assert run("view.hasFocus = false; resize(300); console.log(JSON.stringify(sent))") == []


def test_the_watch_ends_with_the_editor():
    """Runs the shipped code in node, since the suite has no browser; the source is read only to load it."""
    assert run("plugin.destroy(); console.log(JSON.stringify(stopped))") is True


def test_the_editor_is_built_with_it():
    """Building the editor needs a browser, so the line that adds the watch is read."""
    text = (JS_DIR / "documents-view.js").read_text(encoding="utf-8")
    assert "docCmExtensions.keepCaret(CM)," in text.split("function docCmExtensions(CM) {")[1]
