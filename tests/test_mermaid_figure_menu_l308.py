"""Source text: the rows, hover and print are DOM behaviour measured by a sweep; this reads the wiring. L-documents-308: one figure menu on every drawn diagram (chat answer, Read view, Live).

Source-level wiring; the DOM behaviour (rows, hover, print, saved bytes, clipboard) is measured by a sweep
named in the ledger row.
"""
from __future__ import annotations

from tests._app_js import FRONTEND_DIR, frontend_text

MENU = frontend_text("mermaid-figure-menu.js")
DRAW = frontend_text("mermaid-draw.js")
LIVE = frontend_text("documents-mermaid.js")
ENTRIES = frontend_text("lazy-entries.js")


def test_the_menu_is_a_kebab_menu_named_for_what_it_is_for_and_loads_with_the_mermaid_bundle():
    assert 'kebabMenu(rowsFor(figure, source), "Diagram actions")' in MENU
    assert '"/js/mermaid-figure-menu.js"' in ENTRIES.split("mermaid: [")[1].split("]")[0]
    #: No hand-made menu: the file builds no .action-menu or role="menu" of its own.
    assert "action-menu" not in MENU and 'role="menu"' not in MENU


def test_every_row_the_row_asked_for_is_there_once_and_the_exports_are_the_existing_ones():
    for label in ("Copy as image", "Copy source", "Save as SVG", "Save as PNG", "Open as a diagram", "Open a copy in the diagram editor", "Edit as blocks", "Save to Library"):
        assert f"{label}\"" in MENU, label
    for how in ("picture", "svg", "png"):
        assert f'out("{how}")' in MENU
    #: No second rasteriser: the file never draws a canvas or builds a Blob of its own.
    assert "canvas" not in MENU and "new Blob" not in MENU and "toBlob" not in MENU


def test_a_figure_is_given_its_menu_each_time_its_picture_is_shown_but_not_inside_the_builder():
    assert "mermaidShow.menu?.(figure, source)" in DRAW
    assert 'closest(".dgm-picture, .dgm-template-figure")' in MENU
    #: A saved HTML file keeps the picture only.
    assert '".md-mermaid-hit, .md-mermaid-tools"' in DRAW


def test_the_old_per_figure_controls_are_gone_not_layered():
    assert "md-mermaid-as" not in DRAW and "mermaidFill.asDiagram" not in DRAW
    assert "md-mermaid-edit" not in LIVE and 'smallButton("ph:books"' not in LIVE and 'smallButton("ph:squares-four"' not in LIVE
    assert "figure.mermaidHost = {" in LIVE and "wrap.append(figure)" in LIVE


def test_a_chat_answer_makes_a_document_it_cannot_write_back_and_live_writes_back_to_its_fence():
    assert 'figure.closest(".step-answer, .answer")' in MENU and 'file_type: "mmd"' in MENU
    assert "diagramModel.fence(docStr(view.state.doc), this.source, near)" in LIVE


def test_the_corner_button_is_seen_on_hover_and_focus_always_on_touch_and_never_in_print():
    css = (FRONTEND_DIR / "css" / "mermaid-lazy.css").read_text(encoding="utf-8")
    assert ".md-mermaid:is(:hover, :focus-within) > .md-mermaid-tools" in css
    assert "@media (hover: none)" in css and "@media print" in css
    assert "display: none" in css.split("@media print")[2]
