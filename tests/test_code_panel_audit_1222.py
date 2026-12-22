"""Source text: the causes are CSS rules, measured in Chromium; this keeps them.

The code editor's findings from the 2026-12-22 audits (b3 and a3).

What Chromium measured is in each test's words; the static half holds the
cause, so it cannot come back unnoticed.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    match = re.search(r"(?:^|\n)\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", CSS)
    assert match, f"no rule for {selector}"
    return match.group(1)


def test_the_editors_layers_stay_inside_the_editor():
    """The run panel (z-index 300, the library's) painted over the conflict
    question, the palette and Settings: 18 to 36 of 81 points in each."""
    assert "isolation: isolate" in _rule(".doc-editor .cm-editor:not(:has(> .cm-tooltip))")


def test_the_find_bar_is_above_the_pinned_function_line():
    """The pinned line (z-index 3) covered the find field's top half."""
    rule = _rule(":is(.doc-editor, .note-surface) .cm-panels.cm-panels-top")
    assert "z-index: calc(var(--layer-raised) + 2)" in rule
    assert 'zIndex: "3"' in frontend_text("documents-cm-theme-rules.js")
