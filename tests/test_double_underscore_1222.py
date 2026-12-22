"""Source text: one regex of notes-list.js is lifted and run in node; the renderer around it needs a DOM.

Audit c2: "window.__dirname and window.__filename" was drawn with the words between bold."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = (Path(__file__).resolve().parents[1] / "frontend/js/notes-list.js").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_double_underscores_inside_names_are_not_bold():
    rule = SRC[SRC.index("const INLINE_MD_LEGACY =") : SRC.index("\n\n", SRC.index("const INLINE_MD_LEGACY ="))]
    cases = ["window.__dirname and window.__filename", "def __init__(self)", "a__b__c", "this is __bold__.", "(__two words__)"]
    script = rule + f"""
console.log(JSON.stringify({json.dumps(cases)}.map((t) => [...t.matchAll(new RegExp(INLINE_MD_LEGACY, "g"))].map((m) => m[3]).filter(Boolean))));
"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout
    #: "__init__" alone between spaces and a bracket stays bold, as it does in markdown itself.
    assert json.loads(out) == [[], ["init"], [], ["bold"], ["two words"]]
