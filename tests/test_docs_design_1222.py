"""Source text: the document editor's layout after the design pass of 2026-12-22. Each rule here is one a browser shows and
no Python call can: what sits beside what, and what is left out where it would do nothing."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
LAZY = re.sub(r"/\*.*?\*/", "", (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8"), flags=re.S)
HTML = (ROOT / "frontend" / "surfaces" / "documents.html").read_text(encoding="utf-8")


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def test_a_table_cells_marks_are_the_innermost_so_a_selection_never_splits_the_grid():
    """A cell is a grid child. With its mark at the ordinary precedence, a selection or a found word wrapped the cell from
    outside and became the grid child itself, so the row's columns shifted while a word was chosen."""
    cm = _js("documents-cm.js")
    assert re.search(r"Prec\.lowest\([^\n]*cells", cm)


def test_opening_a_document_closes_the_menus_that_belong_to_the_last_one():
    body = _js("documents-surface.js")
    body = body[body.index("async function openDocument(") :]
    body = body[: body.index("docRememberPositionNow();")]
    assert "editorCloseMenu()" in body and "selectionBarHide()" in body


def test_the_save_state_follows_the_title_and_the_views_follow_the_tools():
    identity = HTML[HTML.index("doc-dock-identity") : HTML.index("doc-actions")]
    assert identity.index('id="doc-title"') < identity.index('id="doc-saved"')
    tools = HTML[HTML.index("doc-actions") :]
    assert tools.index('id="doc-code-snippets-open"') < tools.index('class="doc-view-cluster"') < tools.index('id="doc-dock-menu"')


def test_the_editing_views_are_in_the_menu_only_where_the_edit_menu_is_not():
    assert re.search(r"\.doc-dock:has\(\.doc-view-cluster:not\(\.hidden\)\) \.doc-edit-views \{\s*display: none", LAZY)


def test_read_mode_offers_no_control_that_only_an_open_editor_can_use():
    rule = re.search(r"#tab-documents:has\(#doc-panes\.reading\) :is\(([^{]*)\) \{\s*display: none", LAZY)
    assert rule and "#doc-format-show" in rule.group(1) and "#doc-code-snippets-open" in rule.group(1)


def test_split_keeps_the_text_beside_its_preview_and_the_side_panel_at_the_edge():
    assert re.search(r"\.doc-source-wrap\.has-code-side \{\s*display: contents", LAZY)


def test_the_trail_leaves_out_the_title_and_hides_at_the_top():
    outline = _js("documents-outline.js")
    assert 'nav.classList.toggle("is-top", crumbs.length === 1)' in outline
    assert re.search(r"\.doc-crumbs\.is-top \{\s*visibility: hidden", LAZY)


def test_a_wide_table_does_not_make_the_page_as_wide_as_itself():
    """The table's four 6em columns were 373px of a 354px page at 390, and the text wrapped at the table's width."""
    assert re.search(r"\.doc-editor \.cm-content\.cm-lineWrapping \{\s*min-width: 0", LAZY)


def test_read_is_the_cards_own_page():
    dock = (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8")
    base = re.search(r"\n\.doc-preview \{([^}]*)\}", dock).group(1)
    assert "border" not in base and "background" not in base
    assert re.search(r"#doc-preview > :is\(:first-child, \.doc-preview-title \+ \*\) \{\s*margin-top: 0", LAZY)
