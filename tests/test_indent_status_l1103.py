"""Source text: the indent functions are cut out of documents-file-kind.js and run in node, because the editor needs the CodeMirror bundle and a browser.

L-documents-1103: the status bar says the indent in words, a per-document choice (2, 4, 8, a tab) beats the file's detected unit,
and every reader of "the unit" (Enter, Tab, Format, the guides, the checks) asks the one function."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
KIND = (JS / "documents-file-kind.js").read_text(encoding="utf-8")


def _run(setup: str, calls: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    detect = KIND[KIND.index("function docDetectIndent") : KIND.index("  Object.assign(window, { docIndentUnit")]
    script = f"""
const store = {{}};
const prefs = {{ get: (k, d) => (k in store ? store[k] : d), set: (k, v) => {{ store[k] = v; }}, remove: (k) => {{ delete store[k]; }} }};
let currentDoc = {{ id: 7, content: '' }};
const docFileType = () => ({{ ext: 'py', indent: '    ' }});
{detect}
{setup}
console.log(JSON.stringify({calls}));
"""
    return json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True).stdout)


def test_the_unit_is_the_choice_else_the_file_else_the_type():
    out = _run(
        "currentDoc.content = 'function f() {\\n  if (x) {\\n    return 1;\\n  }\\n}\\n';",
        "[docIndentUnit(), (prefs.set('docIndent:7', '8'), docIndentUnit()), (prefs.set('docIndent:7', 'tab'), docIndentUnit()),"
        " (prefs.remove('docIndent:7'), docIndentUnit()), (prefs.set('docIndent:7', 'junk'), docIndentUnit())]",
    )
    assert out == ["  ", "        ", "\t", "  ", "  "]


def test_a_file_with_no_indent_falls_back_to_the_type_and_the_words_name_it():
    out = _run("currentDoc.content = 'one\\ntwo\\n';", "[docIndentUnit(), docIndentWords('    '), docIndentWords('  '), docIndentWords('\\t')]")
    assert out == ["    ", "Spaces: 4", "Spaces: 2", "Tabs"]


def test_the_detected_unit_holds_for_an_open_and_a_reread_follows_the_text():
    out = _run(
        "currentDoc.content = '';",
        "[docIndentUnit(), (currentDoc.content = 'a:\\n  b\\n', docIndentUnit()), docIndentDetected(docFileType(), 'x:\\n        y\\n')]",
    )
    #: Typing into a file that began empty does not change the unit under the hand; "Detect from the file" does.
    assert out == ["    ", "    ", "        "]


def test_every_reader_of_the_unit_asks_one_function():
    for name in ("documents-code.js", "documents-code-check.js", "documents-code-format.js", "documents-edit-keys.js"):
        text = (JS / name).read_text(encoding="utf-8")
        assert 'type.indent || "  "' not in text, name
        assert "docIndentUnit(" in text, name


def test_the_bar_has_a_real_button_with_a_menu_and_the_guide_says_so():
    assert 'id="doc-indent-slot"' in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for row in ('"Spaces: 2"', '"Spaces: 4"', '"Spaces: 8"', '"Tabs"', "Detect from the file"):
        assert row in KIND
    assert 'kebabMenu(rows, "Indentation")' in KIND and "indentation`" in KIND
    assert "Detect from the file" in (ROOT / "src/tessellate/ai/help_topics_core_mid.py").read_text(encoding="utf-8")
