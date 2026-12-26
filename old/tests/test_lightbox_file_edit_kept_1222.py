"""Leaving a half-typed file edit in the viewer asks first (hunt 2026-12-22).

The viewer edits an attached text file in place. One Escape, the Close button,
a click on the backdrop, or an arrow to the next file threw the typed text away
without a word (typed into words.txt in the browser, pressed Escape, reopened:
gone). The popup note editor asks "Discard your changes to this note?" for the
same thing; the viewer now asks it of the file.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

READ = (JS_DIR / "lightbox-read.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_typed_edit_is_asked_about_and_a_clean_one_is_not():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    start = READ.index("    lb.editing = ")
    body = READ[start : READ.index("    lb.cancelEdit = ", start)]
    script = (
        """
let answer = false, asked = 0, opened = "old", closed = 0;
const paged = [], confirmDialog = async () => { asked += 1; return answer; };
const editor = { value: "old", hidden: true, focused: 0, isConnected: true, focus() { this.focused += 1; }, classList: { contains: () => editor.hidden } };
const lb = { docEdit: editor, close: () => { closed += 1; }, show: (i) => paged.push(i) };
"""
        + body
        + """
(async () => {
  const seen = [];
  const leave = async () => { await lb.leave(); seen.push([closed, asked]); };
  await leave();
  editor.hidden = false;
  await leave();
  editor.value = "old and more";
  await leave();
  await lb.go(3);
  const kept = [...paged];
  answer = true;
  await leave();
  await lb.go(4);
  console.log(JSON.stringify({ seen, kept, paged, focused: editor.focused }));
})();
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["seen"] == [[1, 0], [2, 0], [2, 1], [3, 3]]
    assert got["kept"] == [] and got["paged"] == [4], "an arrow asks as well"
    assert got["focused"] == 2, "keeping the edit goes back to the editor"
