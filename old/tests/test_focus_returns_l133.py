"""Source text: focus restoration is browser behaviour that pytest cannot drive, so these tests pin the source that restores it.

Focus goes back where it came from after a rename, a copy and Replace (L-documents-133).

Measured before the fix (scratchpad sweep focusprobe.js, 1440x900): naming a box on the
picture (Enter, type, Enter) left focus on BODY; Copy as Mermaid and Copy as SVG in the
diagram's More menu left BODY; Replace in every document, after a replace or Escape, left
BODY. A keyboard user then starts again from the top of the page.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _slice(name: str, start: str, end: str) -> str:
    text = (JS / name).read_text(encoding="utf-8")
    body = text[text.index(start):]
    return body[: body.index(end)]


@needs_node
def test_a_copy_through_the_hidden_box_gives_focus_back():
    """The fallback copy selects a staging textarea, then removes it: focus went to the page.
    Run under node with a fake document that moves focus as a browser does."""
    source = _slice("chat.js", "function copyViaTextarea(text)", "\nfunction flashCopied")
    script = """
const body = { tag: "body" };
const button = { tag: "button", isConnected: true, focus() { document.activeElement = this; } };
const document = {
  activeElement: button, body,
  createElement: () => ({ tag: "textarea", style: {}, setAttribute() {}, isConnected: true,
    select() { document.activeElement = this; }, setSelectionRange() {},
    remove() { this.isConnected = false; if (document.activeElement === this) document.activeElement = body; } }),
  execCommand: () => true,
};
document.body.appendChild = () => {};
""" + source + """
const copied = copyViaTextarea("flowchart TD");
console.log(JSON.stringify({ copied, at: document.activeElement.tag }));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=True)
    assert json.loads(out.stdout) == {"copied": True, "at": "button"}


def test_a_name_asked_on_the_picture_hands_focus_back():
    """Enter or Escape in the name box returns to where it was asked from (the picture, or the
    dock button that added the box), the picture when that is gone; a click away keeps its target."""
    edges = _slice("diagram-edges.js", "function open(at, was, done", "editing = { cancel")
    opener = edges.index("document.activeElement")
    assert edges.index("editing?.cancel()") <= opener
    end = edges[edges.index("const end = (keep) =>"):]
    assert end.index("document.activeElement === input") < end.index("input.remove()")
    assert end.index("done(input.value.trim())") < end.index("focusBackTo(opener, fig)")


def test_replace_in_every_document_hands_focus_back():
    """The dialog remembers what had focus when it opened; on close, that, or the document's text."""
    rep = (JS / "documents-replace.js").read_text(encoding="utf-8")
    opened = _slice("documents-replace.js", "if (!dialog.open)", "\n")
    assert "docReplace.opener = document.activeElement" in opened
    assert '?.addEventListener("close", () => focusBackTo(docReplace.opener, docCmView?.contentDOM));' in rep
