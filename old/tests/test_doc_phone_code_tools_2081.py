"""Source text: the menu rows and anchors are markup and script text, driven separately in Chromium. A phone's code tools are first rows of the document's ⋯ menu (L-documents-2081).

At 390 the dock folds Format, Assistant and Snippets (and the focus bar's
tools button) to width 0, so a keyboard walk from the title never lands on them;
the way to them is the ⋯ menu (`#doc-dock-menu`), whose phone rows press the real
buttons (`data-click-proxy`). Those rows now sit together, Snippets then Format
then Assistant, right after AI edit, so the route is three Tab presses from the
menu button. `scratchpad/ui-sweeps/docphonetools2081.js` drives it at 390.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.ai import help_chat

HTML = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text(encoding="utf-8")


def _menu_rows() -> list[str]:
    start = HTML.index('id="doc-dock-menu"')
    block = HTML[start : HTML.index("</details>", start)]
    return re.findall(r'data-click-proxy="([^"]+)"', block)


def test_the_three_code_tools_are_the_first_rows_after_ai_edit():
    rows = _menu_rows()
    assert rows[:4] == ["doc-ai", "doc-code-snippets-open", "doc-code-format", "doc-code-assist-open"]


def test_each_row_presses_a_real_button():
    for target in ("doc-code-snippets-open", "doc-code-format", "doc-code-assist-open", "doc-focus-toggle"):
        assert f'id="{target}"' in HTML, target


def test_the_code_rows_are_phone_rows_and_code_only_where_prose_has_none():
    start = HTML.index('id="doc-dock-menu"')
    block = HTML[start : HTML.index("</details>", start)]
    for target in ("doc-code-format", "doc-code-assist-open"):
        row = re.search(r'<button class="([^"]*)"[^>]*data-click-proxy="' + target + '"', block)
        assert row and "doc-phone-only" in row.group(1) and "doc-code-only" in row.group(1), target


def test_help_says_where_the_phone_rows_are():
    #: The Guide's topic says it since the help cards were cut to four rows (2026-12-22).
    assert "on a phone, rows of the ⋯ menu" in next(t["path"] for g in help_chat.help_listing()["groups"] for t in g["topics"] if t["id"] == "code-panel")


def test_the_scripted_code_rows_follow_assistant_not_split_the_three():
    js = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "documents-file-kind.js").read_text(encoding="utf-8")
    assert "[data-click-proxy=\"doc-find-toggle\"]" in js
    assert "[data-click-proxy=\"doc-code-format\"]" not in js
