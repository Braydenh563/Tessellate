"""Audit 1222 (c2): at 390 a note card's facts were bare icons (44x24, no words) beside a line that wraps anyway."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import frontend_text


@pytest.mark.parametrize("phone, opened, folds, icons", [(True, False, 1, 0), (True, True, 0, 0), (False, False, 1, 2)])
def test_a_phones_facts_keep_their_words_and_its_tags_still_fold(phone, opened, folds, icons):
    """An open row on a phone wraps and folds nothing: it was opened to be read (the audit of w-dsgn-notes-1222)."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    js = frontend_text("note-cards-late.js")
    fn = js[js.index("noteMetaFit.decide = (line, kept, width) => {") :]
    fn = fn[: fn.index("\n};\n") + 3]
    script = f"""
const noteMetaFit = {{}};
const matchMedia = (query) => ({{ matches: {json.dumps(phone)} }});
{fn}
const fact = () => ({{ parentElement: {{ matches: () => false }} }});
const line = noteMetaFit.decide({{ folds: ["tag"], meta: {{ closest: () => {json.dumps(opened)} }} }}, {{ natural: 650, spans: [60], words: [[fact(), 100], [fact(), 100]], edited: null }}, 324);
console.log(JSON.stringify([line.fold.length, line.icons.length]));
"""
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30, check=True).stdout
    assert json.loads(out) == [folds, icons]
