"""Source text: the rule is that a handler, a class or a rule exists in the files; the behaviour was driven in the browser at 390 and 1440 (docs batch of 2026-12-21, L-documents-1350 to 1544)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _t(p):
    return (ROOT / "frontend" / p).read_text()


def test_phone_card_returns_to_column_one_1350():
    css = re.sub(r"\s+", "", _t("css/04-chat-dock-appearance.css"))
    assert "@media(max-width:819.98px){.doc-layout>:not(#doc-sidebar){grid-column:1" in css


def test_empty_read_page_offers_edit_1351():
    js = _t("js/documents-preview.js")
    assert "docEmbedFill.readEmpty(preview)" in js and "Nothing written yet." in _t("js/documents-embeds.js")


def test_insert_keeps_the_selection_and_esc_takes_the_slash_back_1352_1356():
    js = _t("js/editor-boot.js")
    i = js.index("function editorOpenMenuByShortcut")
    assert "surface.selectionEnd" in js[i : i + 2500]
    assert "takeBack" in js and "takeBack" in _t("js/editor-selection-bar.js")


def test_keep_case_and_heading_rows_1354():
    js = _t("js/documents-find-panel.js")
    assert "keep-case" in js and "docFindReplaceNext" in js
    assert 'data-md="h1"' in _t("index.html")


def test_pictures_snap_select_and_wrap_1355_1543():
    il = _t("js/image-layout.js")
    assert "options.wrap = true" in il and "cm-md-figure-wrap" in il and "Wrap, picture left" in il
    assert "[0.25, 0.5, 0.75, 1]" in il
    em = _t("js/documents-embeds.js")
    assert "frame.tabIndex = 0" in em and '"ArrowDown"' in em
    assert ".cm-md-image-frame:focus" in _t("css/image-edit-lazy.css")


def test_find_in_selection_and_format_painter_1544():
    cm = _t("js/documents-find-panel.js")
    assert 'name="in-selection"' in cm or '"in-selection"' in cm and "scope?.from" in cm
    cmds = _t("js/documents-commands.js")
    assert 'id: "format-copy"' in cmds and 'id: "format-paste"' in cmds


def test_print_hides_the_open_tabs_row_1105():
    #: Only the sheets print (2026-12-22): the row is hidden with everything else that is not one.
    assert "body.printing-pages > :not(.print-paper)," in _t("css/print-lazy.css").split("@media print {")[1]


def test_tabs_and_crumbs_share_one_row_and_python_banner_is_a_chip_1545():
    html = _t("index.html")
    row = html[html.index('class="doc-trail-row"') :]
    assert row.index('id="doc-tabs-row"') < row.index('id="doc-crumbs"') < row.index("doc-panes")
    css = _t("css/library-lazy.css")
    assert ".doc-trail-row:not(:has(> :not(.hidden)))" in css
    assert 'id="doc-py-chip"' in html
    tools = _t("js/documents-code-tools.js")
    assert 'revealFeature("extra-row", "pyodide")' in tools


def test_phone_graph_zoom_shares_the_new_note_line_1807():
    css = re.sub(r"\s+", " ", _t("css/03-dashboard-widgets.css"))
    i = css.index("#tab-graph:has(.dock-fab) .graph-zoom { right: auto; left: var(--space-3); bottom: clamp(var(--space-1), calc((343px - 100vw) * 1000)")
    assert ".graph-legend-row { bottom: clamp( calc(" in css[i : i + 700]


def test_phone_node_sheet_opens_at_a_peek_1810():
    more = _t("js/graph-popup-more.js")
    assert "(full ? 0.75 : 0.45)" in more
    # Closing puts both back; one statement each, since test_graph_popup_follow reads the drag's own.
    close = more.split("async function closeGraphPopup(", 1)[1].split("\n}\n", 1)[0]
    assert "graphLate.popupDragged = false;" in close and "graphLate.sheetFull = false;" in close
    assert 'id="graph-popup-grow"' in _t("index.html")
    assert "graphLate.sheetFull = !graphLate.sheetFull" in _t("js/graph.js")
