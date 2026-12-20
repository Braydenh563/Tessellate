"""Source text: the lines and widths are drawn by the browser, so this pins the wiring; measured in the running app (Letter, 20 mm
margins: text 175.9 mm = 665 px (the tab's --doc-measure), page 239.4 mm = 904.8 px, the line drawn on pixel row 333 for a content top of -570.6 and a
page of 904.8, so 333.2; A4 landscape wide: 241.0 by 154.0 mm; typing 66 characters, long tasks 3 before and 2 after). L-documents-315."""
from pathlib import Path

VIEW = Path("frontend/js/doc-view.js").read_text(encoding="utf-8")
PRINT = Path("frontend/js/documents-print.js").read_text(encoding="utf-8")
CSS = Path("frontend/css/library-lazy.css").read_text(encoding="utf-8")


def test_page_view_reads_the_print_dialogs_paper_and_margins():
    assert "docPrintSetupRead.paper[setup.size]" in VIEW and "docPrintSetupRead.margins[setup.margin]" in VIEW
    assert "const DOC_PRINT_PAPER = { A4: [210, 297], Letter: [215.9, 279.4] }" in PRINT
    for user in ("documents-export.js", "documents-word.js"):
        assert "docPrintSetupRead.paper[" in Path("frontend/js", user).read_text(encoding="utf-8")


def test_it_is_kept_per_document_and_for_prose_only():
    assert "docViewSave({ page: docViewMap()[docViewId]?.page ? null : true })" in VIEW
    assert "&& !docIsCodeFile()" in VIEW and "docApplyPageView();" in VIEW
    index = Path("frontend/index.html").read_text(encoding="utf-8")
    assert 'id="doc-page-view-menu" class="menu-item doc-dock-menu-item doc-prose-only"' in index
    assert 'id: "page-view"' in Path("frontend/js/documents-commands.js").read_text(encoding="utf-8")


def test_the_lines_are_a_gradient_so_typing_recomputes_nothing():
    assert "docPageSheet.replaceSync(`#tab-documents.doc-page-view" in VIEW and "repeating-linear-gradient(to bottom" in VIEW
    assert "L-documents-315: Page view" in CSS
    assert "ResizeObserver" not in VIEW and "MutationObserver" not in VIEW
