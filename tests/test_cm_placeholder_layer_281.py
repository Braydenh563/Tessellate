"""Source text: the rule is that no editor builds its own CodeMirror placeholder; that is a fact about every script, read across all of them.

An editor's placeholder is drawn on a layer, never inside the empty line (L-ui-modernisation-281).

The owner, Capture: "the caret is 3 lines tall". Chromium draws a native caret as tall as its line
box, and CodeMirror's placeholder is a widget inside the empty line: in the line's flow it made the
line as tall as its three wrapped lines (measured: caret 71px with the placeholder static, 24px
absolute). Absolute held only while the theme rule did; on a layer the line holds nothing but its
`<br>`, so the caret is a line tall whatever styles the placeholder.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
THEME = (JS / "documents-cm-theme.js").read_text(encoding="utf-8")


def _function(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    depth, i = 0, text.index("{", start)
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[start : j + 1]
    raise AssertionError(name)


def test_no_editor_puts_its_placeholder_in_the_line() -> None:
    offenders = [p.name for p in sorted(JS.glob("*.js")) if "CM.view.placeholder(" in p.read_text(encoding="utf-8")]
    assert offenders == [], f"CodeMirror's placeholder is a widget in the empty line: {offenders}"
    for name in ("documents-view.js", "documents-surface.js", "documents-wiring.js"):
        assert "docCmPlaceholder(CM, " in (JS / name).read_text(encoding="utf-8"), name


def test_the_placeholder_sits_where_the_first_line_starts_and_only_while_the_doc_is_empty() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    rule = re.search(r'"\.cm-placeholder":\s*\{([^}]*)\}', THEME)
    assert rule and "maxWidth" not in rule.group(1), "a layer is sized 0: a percentage cap would wrap every word"
    script = (
        "const CM = { view: { layer: (c) => c, EditorView: { contentAttributes: { of: (a) => ({ attrs: a }) } } } };"
        "globalThis.getComputedStyle = () => ({ paddingLeft: '6px', paddingRight: '4px', fontFamily: 'F', fontSize: '15px', fontWeight: '400', lineHeight: '24px', letterSpacing: 'normal' });"
        + _function(THEME, "docCmPlaceholder")
        + ";const [layer, attrs] = docCmPlaceholder(CM, 'Type anything');"
        "const line = { getBoundingClientRect: () => ({ left: 130, top: 90, width: 410 }) };"
        "const view = (length, scale = 1) => ({ state: { doc: { length } }, scaleX: scale, scaleY: scale, contentDOM: { firstChild: line },"
        " scrollDOM: { scrollLeft: 0, scrollTop: 20, getBoundingClientRect: () => ({ left: 100, top: 50 }) } });"
        "const [mark] = layer.markers(view(0));"
        "const out = { attrs: attrs.attrs, full: layer.markers(view(3)).length, at: [mark.left, mark.top, mark.width], same: mark.eq(layer.markers(view(0))[0]),"
        " zoomed: layer.markers(view(0, 2))[0].left, redraw: layer.update({ docChanged: false, geometryChanged: true, viewportChanged: false }), above: layer.above };"
        "console.log(JSON.stringify(out));"
    )
    out = json.loads(subprocess.run([node, "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout)
    assert out["attrs"] == {"aria-placeholder": "Type anything"}
    assert out["full"] == 0  # a doc with text shows no placeholder
    assert out["at"] == [36, 60, 400]  # line left 130 - base 100 + padding 6; top 90 - (50 - 20); width 410 - 6 - 4
    assert out["same"] is True and out["redraw"] is True and out["above"] is False
    assert out["zoomed"] == 21  # at a scale of 2: (130 - 100) / 2, plus the 6px padding in CSS pixels
