"""Source text: the function is cut out of documents-file-kind.js and run in node, because the editor itself needs the CodeMirror bundle and a browser.

L-documents-281: Enter in a 4-space file inserts 4 spaces, in a 2-space file 2, in a tab file a tab."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SOURCE = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "documents-file-kind.js").read_text(encoding="utf-8")


def _detect(texts):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    start = SOURCE.index("function docDetectIndent")
    fn = SOURCE[start : SOURCE.index("\n  }\n", start) + 5]
    script = fn + f"console.log(JSON.stringify({json.dumps(texts)}.map((t) => docDetectIndent(t, 'FB'))));"
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout)


def test_the_indent_is_read_from_the_file():
    four = "def f():\n    if x:\n        return 1\n    return 2\n"
    two = "function f() {\n  if (x) {\n    return 1;\n  }\n  return 2;\n}\n"
    tabs = "func f() {\n\tif x {\n\t\treturn 1\n\t}\n}\n"
    assert _detect([four, two, tabs, "no indent\nat all\n", ""]) == ["    ", "  ", "\t", "FB", "FB"]
