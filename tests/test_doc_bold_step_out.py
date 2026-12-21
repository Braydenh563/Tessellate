"""Source text: the function is extracted from its classic script and run in node (no module exports).

L-documents-1348: Ctrl+B (or Ctrl+I) pressed again with the caret just
before the closing marker steps out of the run, the way a word processor's
toggle ends bold. Measured before: Ctrl+B, type, Ctrl+B, type saved
'Some **bold** end****' (a second pair with nothing in it)."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "frontend" / "js" / "documents-md-actions.js"


def _wrap_fn() -> str:
    text = SRC.read_text(encoding="utf-8")
    start = text.index("function wrapDocSelection(")
    return text[start : text.index("\n  }\n", start) + 4]


def _run(value, start, end, marker, placeholder):
    script = (
        "let edits = 0; const box = { value: %s, selectionStart: %d, selectionEnd: %d, focus() {},"
        " setSelectionRange(a, b) { this.selectionStart = a; this.selectionEnd = b; } };"
        "function docUndoBreak() {} function docSurfaceById() { return box; }"
        "function finishMarkdownEdit() { edits += 1; }\n%s\n"
        "wrapDocSelection(%s, %s);"
        "console.log(JSON.stringify([box.value, box.selectionStart, box.selectionEnd, edits]));"
    ) % (json.dumps(value), start, end, _wrap_fn(), json.dumps(marker), json.dumps(placeholder))
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.mark.parametrize(
    ("value", "marker"),
    [("Some **bold**", "**"), ("Some *it*", "*"), ("a `x`", "`"), ("**a** and **b**", "**")],
)
def test_second_press_steps_past_the_closing_marker(value, marker):
    caret = len(value) - len(marker)
    got = _run(value, caret, caret, marker, "text")
    assert got == [value, len(value), len(value), 0]


def test_typing_after_the_step_out_is_plain():
    value, start, end, _ = _run("Some **bold**", 11, 11, "**", "bold text")
    assert value + " end" == "Some **bold** end"
    assert start == end == len(value)


def test_caret_before_an_opening_marker_still_inserts():
    # '**' at the caret opens a run (even count before it): not a closing marker.
    got = _run("x **b**", 2, 2, "**", "bold text")
    assert got[0] == "x **bold text****b**"
    assert got[3] == 1


def test_bold_closing_is_not_an_italic_closing():
    # Ctrl+I before a '**' that closes bold must not step out of the bold run.
    got = _run("Some **bold**", 11, 11, "*", "text")
    assert got[3] == 1 and "*text*" in got[0]


def test_empty_pair_is_removed():
    assert _run("Some ****", 7, 7, "**", "bold text")[0] == "Some "
