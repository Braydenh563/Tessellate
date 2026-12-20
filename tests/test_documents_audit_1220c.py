"""Source text: the prose editor's 1220 audit rows (L-documents-277 and after) are measured in the running app, which pytest cannot drive; these hold the wiring a browser-less run can see."""
from __future__ import annotations

from tests._app_js import documents_text

DOCS = documents_text()


def _body(name: str) -> str:
    at = DOCS.index(f"function {name}(")
    return DOCS[at : DOCS.index("\n}\n", at)]


def test_ctrl_h_puts_the_caret_in_find_with_the_replace_row_shown():
    #: L-documents-277: typing the term is the first thing anyone does; it went into "Replace with".
    body = _body("docOpenReplace")
    assert "toggleDocFindBar(true)" in body
    assert "input[name=search]" in body and "input[name=replace]" not in body


def test_the_editor_more_menu_is_capped_to_the_room_and_scrolls():
    #: L-documents-313: measured 800x600 and 390x800 (prose and code): the list is capped to the room between its
    #: opener and the status bar (`menuSidePlan`), scrolls (`overflow-y: auto`), nothing is covered, arrows keep the row in view.
    from pathlib import Path

    nav = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "navigation.js").read_text(encoding="utf-8")
    body = nav[nav.index("function placeDockMenuInWindow(") :]
    body = body[: body.index("\n}\n")]
    assert "menuSidePlan(" in body and 'list.style.overflowY = "auto"' in body


def test_go_to_heading_is_a_palette_command_on_the_picker_recipe():
    #: L-documents-317: the outline already scans headings (`docScanHeadings`) and jumps (`jumpToDocLine`); the command
    #: lists them in `pickerDialog` (a combobox over a listbox, so Up, Down, Enter and Escape work) and reuses both.
    assert 'id: "goto-heading"' in DOCS and 'label: "Go to a heading"' in DOCS
    body = _body("docGoToHeading")
    assert "docScanHeadings(" in body and "jumpToDocLine(" in body
    assert "pickerDialog(" in body and "pickerListbox(" in body


def test_a_read_view_draws_mermaid_blocks_near_the_viewport_one_task_each():
    #: L-documents-276: Read holds each block's room and draws it when it is within a screen of the viewport, one diagram
    #: per task; a print or an HTML export draws what is left before it reads the page.
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "frontend"
    draw = (root / "js" / "mermaid-lazy-draw.js").read_text(encoding="utf-8")
    mermaid = (root / "js" / "documents-mermaid.js").read_text(encoding="utf-8")
    assert "mermaidDrawIn(container, { lazy: true })" in mermaid
    assert "await mermaidDrawIn.rest();" in mermaid[mermaid.index("async function docMermaidWhenDrawn") :]
    assert "new IntersectionObserver(" in draw and "await yieldTask();" in draw
    assert '"/js/mermaid-lazy-draw.js"' in (root / "js" / "lazy-entries.js").read_text(encoding="utf-8")
    assert 'data-mermaid-state="held"' in (root / "css" / "mermaid-lazy.css").read_text(encoding="utf-8")



def test_the_toolbar_fit_is_memoised_on_width_and_tools_and_a_late_font_clears_it():
    """L-documents-309: a refit at the same strip width over the same tools is skipped, as `ocrFitDock` does."""
    src = DOCS
    fit = src[src.index("function fitDocToolbarRow(bar) {"):]
    fit = fit[: fit.index("\n  function ", 10)]
    assert "bar.dataset.fitKey === fitKey" in fit and "docToolbarLayoutSignature(bar)" in fit
    assert "delete bar.dataset.fitKey" in src
    assert 'if (late) for (const bar of document.querySelectorAll(".doc-toolbar")) delete bar.dataset.fitKey' in src
