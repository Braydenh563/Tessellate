"""Leaving a half-typed file edit in the viewer asks first (hunt 2026-12-22).

The viewer edits an attached text file in place. One Escape, the Close button,
a click on the backdrop, or an arrow to the next file threw the typed text away
without a word (typed into words.txt in the browser, pressed Escape, reopened:
gone). The popup note editor asks "Discard your changes to this note?" for the
same thing; the viewer now asks it of the file.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

KEYS = (JS_DIR / "lightbox-keys.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_typed_edit_is_asked_about_and_a_clean_one_is_not():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    start = KEYS.index("    lb.mayLeaveEdit = ")
    body = KEYS[start : KEYS.index("\n    };\n", start) + 8]
    script = (
        """
let answer = false, asked = 0;
const confirmDialog = async () => { asked += 1; return answer; };
const editor = { value: "old", hidden: true, focused: 0, focus() { this.focused += 1; }, classList: { contains: () => editor.hidden } };
const lb = { docEdit: editor, lightboxEditTarget: null };
"""
        + body
        + """
(async () => {
  const seen = [];
  const ask = async () => seen.push([await lb.mayLeaveEdit(), asked]);
  await ask();
  lb.lightboxEditTarget = { text: "old" }; editor.hidden = false;
  await ask();
  editor.value = "old and more";
  await ask();
  answer = true;
  await ask();
  editor.hidden = true;
  await ask();
  console.log(JSON.stringify({ seen, focused: editor.focused }));
})();
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["seen"] == [[True, 0], [True, 0], [False, 1], [True, 2], [True, 2]]
    assert got["focused"] == 1, "keeping the edit goes back to the editor"


def test_every_way_out_goes_through_the_question():
    """Read from source: the wiring between files, which only a browser would run end to end."""
    assert re.search(r"lb\.leave = async \(\) => \{\s+if \(await lb\.mayLeaveEdit\(\)\) lb\.close\(\);", KEYS)
    assert 'wireBackdropClose(lb.overlay, lb.leave,' in KEYS
    assert 'lb.closeBtn.addEventListener("click", lb.leave);' in KEYS
    escape = KEYS[KEYS.index('if (e.key === "Escape") {') :][:500]
    assert "lb.leave()" in escape and "lb.close()" not in escape
    doc = (JS_DIR / "lightbox-doc.js").read_text(encoding="utf-8")
    show = doc[doc.index("async function show(i) {") :][:200]
    assert "if (!(await lb.mayLeaveEdit())) return;" in show
