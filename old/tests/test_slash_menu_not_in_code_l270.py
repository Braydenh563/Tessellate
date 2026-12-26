"""Source text: editorTokenAt reads the live CodeMirror tree, so the guard is
checked in the files; the menu staying shut in a fence was measured in the page."""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1] / "frontend/js"
SRC = (ROOT / "editor.js").read_text()
LOAD = (ROOT / "documents-cm-load.js").read_text()


def test_slash_menu_skips_code_and_front_matter():
    assert 'if (doc && (trigger === "/" || trigger === "@") && window.docCmParts?.caretInCode(textarea.view.state, caret)) return null;' in SRC
    body = LOAD[LOAD.index("docCmParts.caretInCode"):][:600]
    for name in ("FencedCode", "CodeBlock", "InlineCode", "FrontMatter"):
        assert name in body
