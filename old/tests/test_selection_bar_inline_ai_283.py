"""Source text: the inline AI row opens inside the selection bar, one recipe (L-ui-modernisation-283).

UI_MODERNISATION_PLAN 13.2, the Note editor row: "fold the four into two (bar
and slash)". The LEDGER row's decision: "the inline AI row opens inside the
selection bar's own box instead of a second positioned bar". Measured with
the session sweep (bar height, control count, Tab reach at 390 and 1440,
recorded in CHANGELOG); these pin the wiring.
"""
from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text
from tests._design import design_text

ROOT = Path(__file__).resolve().parents[1]
CSS = "\n".join(p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "css").glob("*.css")))
INLINE = frontend_text("editor-inline-ai.js")
BAR = frontend_text("editor-selection-bar.js")
DESIGN = design_text()


def _body(text: str, name: str) -> str:
    start = text.index(f"function {name}(")
    after = re.search(r"\n(?:async )?function ", text[start + 1 :])
    return text[start : start + 1 + after.start()] if after else text[start:]


def test_there_is_no_second_positioned_bar() -> None:
    """Replace, not layer: no `#inline-ai` element and no `.inline-ai` rule
    anywhere, so the old floating card cannot come back beside the bar."""
    assert '"inline-ai"' not in INLINE and "inline-ai-" not in INLINE
    assert not re.search(r"\.inline-ai\b", CSS), "a .inline-ai rule is still in the stylesheets"


def test_the_ai_row_is_built_inside_the_selection_bar() -> None:
    """The row is a child of `#selection-bar` (`selectionBarElement`), and
    opening it puts the bar into its AI state rather than hiding it."""
    build = _body(INLINE, "inlineAiElement")
    assert "selectionBarElement()" in build and "selection-bar-ai" in build
    opened = _body(INLINE, "inlineAiOpen")
    assert "selectionBarHide()" not in opened
    assert re.search(r'classList\.add\("is-ai"\)', INLINE)


def test_the_bar_does_not_hide_itself_while_the_ai_row_is_open() -> None:
    """`selectionBarSync` used to hide the bar so the two would not stack; with
    one box it re-anchors the AI row instead (it follows a scroll now)."""
    sync = _body(BAR, "selectionBarSync")
    assert 'phase !== "idle") return selectionBarHide()' not in sync
    assert "inlineAiPosition()" in sync


def test_the_bar_is_one_row_with_no_wrap_state() -> None:
    """The bar fits one row at 390 since its headings and quote moved behind Turn into
    (w-dsgn-editor-1222), so the state that squared a wrapped bar's corners is gone, here and in the AI row."""
    assert "is-wrapped" not in BAR and "is-wrapped" not in INLINE


def test_tab_stays_inside_the_ai_row() -> None:
    """Keyboard reach (measured before: Tab from Close left the bar for the
    page body, where Esc no longer closed it)."""
    assert re.search(r'event\.key === "Tab"[\s\S]{0,600}inlineAiFocusables', INLINE)


def test_ctrl_j_reaches_the_document_engine() -> None:
    """The shortcut took only a `<textarea>`; the document editor is the
    engine, so Ctrl+J did nothing there (measured: no bar opened)."""
    run = frontend_text("shortcut-run.js")
    block = run[run.index("inlineAi: () =>") :][:600]
    assert "editorSurfaceFor(" in block and "HTMLTextAreaElement" not in block


def test_the_recipe_names_the_one_bar() -> None:
    assert "`.selection-bar-ai`" in DESIGN and "L-ui-modernisation-283" in DESIGN


def test_the_phone_bar_leaves_out_what_the_foot_turn_into_holds() -> None:
    """L-ui-modernisation-303: below 600 the document's foot has Turn into
    (`#doc-phone-turn`, Quote among its rows), so the bar drops its own Turn
    into and Quote; measured, eight 44px buttons wrapped to 102px at 390."""
    show = _body(BAR, "selectionBarShow")
    assert re.search(r'#doc-phone-turn[\s\S]{0,200}onFoot\.add\("quote"\)[\s\S]{0,80}turn\.hidden = true', show)
