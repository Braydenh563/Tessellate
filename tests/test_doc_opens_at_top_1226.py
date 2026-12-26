"""Source text: the scroll is the editor's own, in a browser, and was measured there.

The function runs in node: a document with no saved place opens at its very top, not at the last document's scroll."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SURFACE = (Path(__file__).resolve().parents[1] / "frontend/js/documents-surface.js").read_text(encoding="utf-8")
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _opened(saved: dict | None) -> dict:
    """Open document 2 with the scroller left at 65 by the document before it; what the editor was told."""
    start = SURFACE.index("  function docRestorePosition(id) {")
    fn = SURFACE[start : SURFACE.index("\n  }\n", start) + 5]
    script = f"""
const said = [];
const text = "A title\\nThe second line\\nThe third line";
const view = {{ scrollDOM: {{ scrollTop: 65 }}, dispatch: (spec) => said.push(spec),
  state: {{ doc: {{ length: text.length, line: () => ({{ to: 7 }}) }} }} }};
globalThis.window = {{ CM6: {{ view: {{ EditorView: {{ scrollIntoView: (at) => ({{ at }}) }} }} }} }};
const currentDoc = {{}};
const renderMarkdown = {{}};
const lazyScript = async () => false;
const docSurface = () => ({{ kind: "codemirror", view }});
const docPositionsRead = () => ({json.dumps({"2": saved} if saved else {})});
{fn}
docRestorePosition(2);
process.stdout.write(JSON.stringify({{ scroll: view.scrollDOM.scrollTop, said }}));
"""
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_a_document_never_opened_starts_at_the_top():
    assert _opened(None) == {"scroll": 0, "said": []}


def test_a_place_on_the_first_line_is_the_top_and_keeps_its_caret():
    assert _opened({"head": 12, "top": 0}) == {"scroll": 0, "said": [{"selection": {"anchor": 12}}]}


def test_a_place_further_down_is_gone_back_to():
    assert _opened({"head": 0, "top": 24})["said"] == [{"selection": {"anchor": 0}, "effects": {"at": 24}}]
