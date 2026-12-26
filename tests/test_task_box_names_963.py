"""L-world-class-963: a task's checkbox is named by its task. In the editor and
in a line of prose it read "Not done", so two boxes in one note were the same
"checkbox, not checked, Not done" to a screen reader."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest
from tests._app_js import frontend_text

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node not installed")


def _slice(name: str, start: str, end: str) -> str:
    src = frontend_text(name)
    at = src.index(start)
    return src[at : src.index(end, at)]


def test_an_inline_box_and_a_named_task():
    helper = _slice("notes-list.js", "appendPlainText.taskName =", "\n")
    helper = _slice("notes-list.js", "const INLINE_BOX_RE", "\n") + "\n" + helper
    inline = _slice("notes-list.js", "function appendPlainText(", "//: A task box is named")
    js = f"""
const document = {{ createElement: () => ({{}}) }};
{inline}
{helper}
const made = [];
appendPlainText({{ append: (...a) => made.push(...a.filter((x) => typeof x === "object")) }},
  "buy [ ] **milk** [x] eggs\\nnext");
console.log(JSON.stringify(made.map((b) => b.ariaLabel)));
"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["To do: milk", "Done: eggs"]


def test_every_interactive_box_names_its_task():
    """Source text: the editor's widget and the map's box need CodeMirror and d3 to run."""
    widgets = frontend_text("documents-cm-widgets.js")
    assert 'box.setAttribute("aria-label", appendPlainText.taskName(this.checked, this.words));' in widgets
    assert "other.words === this.words" in widgets
    assert widgets.count("new DocTaskWidget(") == 1 and "doc.lineAt(node.to).to" in frontend_text("documents-cm.js")
    assert 'box.setAttribute("aria-label", appendPlainText.taskName(task === "done", wbMapLabel(d)));' in frontend_text("whiteboard-map-notes.js")
