"""Source text: the worker runs in a browser, so node loads the real files and these tests also read their source.

Documents worker rows of 2026-12-06 (L-documents-170 and 171), run in node on the real files."""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from tests.test_diagram_builder import MERMAID, OPS, _region

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _node(code: str):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as handle:
        handle.write(code)
    try:
        out = subprocess.run(["node", handle.name], capture_output=True, text=True, timeout=30, check=True)
    finally:
        Path(handle.name).unlink(missing_ok=True)
    return json.loads(out.stdout)


@needs_node
def test_the_block_menu_knows_why_a_move_cannot_act():
    """L-documents-170: Move up on the first block did nothing and said so only in the live line. `whyNot` is the reason the
    menu row dims with; "" where the move acts."""
    outline = (JS / "diagram-outline.js").read_text(encoding="utf-8")
    code = (
        _region(MERMAID, "DIAGRAM-MODEL")
        + "\n"
        + _region(OPS, "DIAGRAM-OPS")
        + "\n"
        + "diagramModel.ops = diagramOps;\n"
        + outline
        + """
const m = diagramModel.parse("flowchart TD\\n  A[One]\\n  B[Two]\\n  C[Three]\\n");
const w = (k, d) => diagramModel.outline.whyNot(m, k, d);
console.log(JSON.stringify([w("n:A", -1), w("n:C", 1), w("n:B", -1), w("n:B", 1)]));
"""
    )
    first, last, mid_up, mid_down = _node(code)
    assert first == "is already first" and last == "is already last"
    assert mid_up == "" or "branch" in mid_up
    assert mid_down == "" or "branch" in mid_down


def test_the_block_menu_dims_rows_that_cannot_act():
    """The block menu dims rows that cannot act: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    outline = (JS / "diagram-outline.js").read_text(encoding="utf-8")
    assert "disabled: Boolean(why), title: why || undefined" in outline
    assert "There is no group just above to nest into." in outline and "It is not inside a group." in outline
    assert "outline.moveRows(S, helpers, key)" in (JS / "diagram-builder.js").read_text(encoding="utf-8")


@needs_node
def test_undo_and_redo_name_the_change():
    """L-documents-171: Undo said only "Undone.". It now says "Undone: Moved Two up." from the trail `commit` keeps."""
    kindbar = (JS / "diagram-kindbar.js").read_text(encoding="utf-8")
    hist = kindbar[kindbar.index("  function hist(S, say) {") :]
    hist = hist[: hist.index("\n  }\n") + 4]
    code = (
        hist
        + """
const said = [];
let at = 1;
const S = { source: "b", trail: { done: [{ said: "Moved Two up.", src: "b" }], undone: [] } };
const io = {
  undo: () => at > 0 && ((at -= 1), (S.source = "a"), true),
  redo: () => at < 1 && ((at += 1), (S.source = "b"), true),
};
S.io = io;
hist(S, (_, text) => said.push(text));
io.undo(); io.undo(); io.redo(); io.redo();
console.log(JSON.stringify(said));
"""
    )
    assert _node(code) == ["Undone: Moved Two up.", "Nothing to undo.", "Redone: Moved Two up.", "Nothing to redo."]
    assert "trail.done.push({ said, src: S.source });" in (JS / "diagram-builder.js").read_text(encoding="utf-8")
