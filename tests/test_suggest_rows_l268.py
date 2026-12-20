"""Source text: the row layout needs a browser (measured: at the narrowest dock, 238px, every flagged word was clipped, scrollWidth over clientWidth, 8 of 8 rows; after, 0 of 8); the wording is run through node.

L-documents-268: Harper's "The canonical dictionary spelling is ..." is rewritten in plain words.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _messages(lines):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    source = (ROOT / "frontend" / "js" / "documents-prose-grammar.js").read_text(encoding="utf-8")
    start = source.index("const DOC_GRAMMAR_DASH")
    body = source[start : source.index("\n}\n", source.index("function docGrammarMessage")) + 3]
    script = body + f"console.log(JSON.stringify({json.dumps(lines)}.map(docGrammarMessage)));"
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout)


def test_the_dictionary_message_reads_in_plain_words():
    out = _messages(["The canonical dictionary spelling is `GitHub`.", "The canonical dictionary spelling is title case: `Paris`.", "Use `a` here"])
    assert out == ["Usually written \u201cGitHub\u201d.", "Usually written in title case: \u201cParis\u201d.", "Use \u201ca\u201d here"]
    assert not any("canonical" in line for line in out)


def test_a_stacked_row_wraps_the_flagged_text_and_clamps_the_reason():
    css = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
    block = css[css.index("@container doc-prose (max-width: 34rem)") :].split("\n}\n")[0]
    assert "flex: 1 1 0" in block
    assert "overflow-wrap: anywhere" in block
    assert "-webkit-line-clamp: 2" in block
