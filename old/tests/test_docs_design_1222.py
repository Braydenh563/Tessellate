"""Source text: the document editor's layout after the design pass of 2026-12-22. Each rule here is one a browser shows and
no Python call can: what sits beside what, and what is left out where it would do nothing."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.test_doc_comments import comment_source

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
LAZY = re.sub(r"/\*.*?\*/", "", (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8"), flags=re.S)
HTML = (ROOT / "frontend" / "surfaces" / "documents.html").read_text(encoding="utf-8")


def _hidden_in_read(control: str) -> bool:
    """The control is one of the selectors of a rule that draws nothing while a document is read."""
    rules = [rule.split("{") for rule in LAZY.split("}")]
    lines = [line.strip() for rule in rules if rule[-1].strip() == "display: none;" for line in rule[-2].split(",\n")]
    return any(line.startswith("#tab-documents:has(#doc-panes.reading) ") and line.endswith(control) for line in lines)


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
    assert "docViewState.closeOverlays(id)" in body
    helper = _js("documents-view.js").split("closeOverlays(id) {", 1)[1].split("\n  },", 1)[0]
    assert "editorCloseMenu()" in helper and "selectionBarHide()" in helper and "doc-history-dialog" in helper


def test_the_save_state_follows_the_title_and_the_views_follow_the_tools():
    identity = HTML[HTML.index("doc-dock-identity") : HTML.index("doc-actions")]
    assert identity.index('id="doc-title"') < identity.index('id="doc-saved"')
    tools = HTML[HTML.index("doc-actions") :]
    assert tools.index('id="doc-code-snippets-open"') < tools.index('class="doc-view-cluster"') < tools.index('id="doc-dock-menu"')


def test_the_editing_views_are_in_the_menu_only_where_the_edit_menu_is_not():
    assert re.search(r"\.doc-dock:has\(\.doc-view-cluster:not\(\.hidden\)\) \.doc-edit-views \{\s*display: none", LAZY)


def test_read_mode_offers_no_control_that_only_an_open_editor_can_use():
    #: One selector per line since the lists were written out (443c346e95): each control is still named.
    for control in ("#doc-format-show", "#doc-format-toggle", "#doc-code-snippets-open", '[data-click-proxy="doc-code-snippets-open"]'):
        assert _hidden_in_read(control), control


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


def test_a_callout_starts_and_ends_as_one_box():
    assert "cm-md-callout-head" in _js("documents-cm.js") and "cm-md-callout-end" in _js("documents-cm.js")
    rules = _js("documents-cm-theme-rules.js")
    assert ".cm-md-callout-head" in rules and ".cm-md-callout-end" in rules


def test_the_formatting_strip_sits_on_the_page_it_formats():
    """The tabs and the heading trail were between the strip and the page, so three bands stacked in the wrong order."""
    assert HTML.index("doc-trail-row") < HTML.index('id="doc-toolbar"')


def test_a_grid_deletes_from_its_menu_and_adds_from_its_bar():
    """Two red-worded Deletes sat at the weight of Add on a bar pressed all day."""
    grid = _js("documents-csvgrid.js")
    menu = grid[grid.index("kebabMenu(") :]
    assert '"Delete row"' in menu and '"Delete column"' in menu


def test_a_saved_version_leads_with_its_name_or_its_date():
    history = _js("documents-history.js")
    assert "doc-history-name" in history
    index = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    dialog = index[index.index('id="doc-history-dialog"') :]
    dialog = dialog[: dialog.index("</sheet-host>")]
    empty = dialog[dialog.index('id="doc-history-empty"') :]
    assert "empty-title" in empty and "empty-icon" in empty
    #: one way out in the head; the foot repeated it
    assert dialog.count(">Close<") == 0


def test_print_shows_only_the_rows_the_format_has():
    """Three disabled rows under a switch that is off were a third of the dialog."""
    dialog = _js("print-dialog.js")
    assert "KINDS[d.setup.format]" in dialog and 'classList.toggle("hidden"' in dialog
    assert "preventScroll: true" in dialog


def test_snippets_are_one_line_each_and_only_yours_are_marked():
    """"Built-in" was on every row of a list that is all built in, and the tags were a second line of code type."""
    row = _js("documents-codekit.js").split("function docSnippetRow(", 1)[1].split("\n}\n", 1)[0]
    assert '"Built-in"' not in row and "is-keyword" in row
    render = _js("documents-codekit.js").split("function docSnippetsRender(", 1)[1].split("\n}\n", 1)[0]
    assert '"Yours"' in render


def test_the_outline_has_one_heading():
    tab = HTML[HTML.index('id="doc-sidebar-outline"') :]
    tab = tab[: tab.index('id="doc-outline"')]
    assert tab.count("Outline <span") == 1 and "This document" not in tab


@pytest.mark.parametrize(
    ("text", "read"),
    [
        ("a ==covered space==%%why?%% for the kiln", "a ==covered space== for the kiln"),
        ("a word %%why?%% for the kiln", "a word for the kiln"),
        ("%%why?%% For the kiln", "For the kiln"),
        ("kiln %%hot?%%fired", "kiln fired"),
        ("- %%x%%item one", "- item one"),
        ("# %%name%%Title two", "# Title two"),
        ("a word %%x%%, then", "a word, then"),
        ("One.\n%%only a remark%%\nTwo.", "One.\nTwo."),
        ("Trailing newline kept %%remark%%\n", "Trailing newline kept\n"),
    ],
)
def test_a_remark_against_its_word_does_not_join_the_next_one(text, read):
    """Read and every export showed "covered spacefor the kiln". Read against the editor's own strip: the server's
    second copy had no caller and is gone."""
    node = shutil.which("node")
    if not node:  # pragma: no cover - node is in the sandbox and in CI
        pytest.skip("node is not available")
    run = f"{comment_source()};process.stdout.write(docCommentStrip({json.dumps(text)}))"
    out = subprocess.run([node, "-e", run], capture_output=True, text=True, timeout=60, check=False)
    assert out.returncode == 0, out.stderr
    assert out.stdout == read


def test_the_empty_outline_speaks_of_the_file_it_is_in():
    commands = _js("documents-commands.js")
    assert "renderDocOutline.emptyWords" in commands
    words = commands.split("renderDocOutline.emptyWords = ", 1)[1][:400]
    assert "previewable" in words and "Headings you write" in words


def test_read_has_no_formatting_strip_and_its_lists_start_where_the_editor_draws_them():
    assert _hidden_in_read("#doc-toolbar")
    for lists in (r"#doc-preview > ul,\n#doc-preview > ol", r"#doc-preview li > ul,\n#doc-preview li > ol"):
        assert re.search(lists + r" \{\s*padding-inline-start: var\(--space-8\)", LAZY), lists


def test_the_open_tab_is_in_sight():
    """The third tab on a phone was past the strip's edge."""
    render = _js("documents-tabs.js").split("function docTabsRender(", 1)[1].split("\n  }\n", 1)[0]
    assert "openTabInView.write(openTabInView.read());" in render.split("strip.appendChild(tab)", 1)[1]


def test_a_narrow_status_bar_drops_whole_facts():
    code = _js("documents-scroll-status.js").split("function renderDocCodeCounts(", 1)[1].split("\n  }\n", 1)[0]
    assert '"doc-count-more"' in code
    assert re.search(r"max-width: 819\.98px\) \{\s*#doc-counts > \.doc-count-chars,\s*#doc-counts > \.doc-count-more \{\s*display: none", LAZY)


def test_a_group_stacked_in_a_docks_menu_comes_back_the_next_time_it_opens():
    """On a phone Editing view was gone from the ⋯ menu after one use, so Split could not be left for Source."""
    close = _js("menus.js").split("function closeActionMenus(", 1)[1].split("\n  }\n", 1)[0]
    assert re.search(r'menu\.closest\("\.menu-group-open"\);\s*wrap\?\.classList\.remove\("menu-group-open"\);\s*wrap\?\.parentElement\.classList\.remove\("menu-nested"\)', close)


def test_split_parts_its_panes_once_and_keeps_suggestions_at_the_edge():
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "frontend" / "css" / "04-chat-dock-appearance.css").read_text(encoding="utf-8"), flags=re.S)
    rules = re.findall(r"(?:(?<=[{}])|\A)([^{}]*#doc-panes\.split>\.doc-preview) \{([^}]*)\}", css)
    assert [("doc-source-wrap" in head) for head, body in rules if "border" in body] == [False, False]
    assert re.search(r"max-width: 60rem\) \{.*?#doc-panes\.split>\.doc-preview \{\s*border-inline-start: 0;\s*border-block-start: 1px", css, re.S)
    assert re.search(r"> \.doc-prose-resize,[^{}]*> #doc-prose-panel \{\s*order: 4", LAZY)


def test_a_remarks_pin_opens_the_panel_it_points_at():
    """On a phone the panel is a sheet: a press on the pin drew the row inside a shut one."""
    show = _js("documents-comments.js").split("function docShowComment(", 1)[1].split("\n  }\n", 1)[0]
    assert "sidebar-sheet-open" in show and "sidebar-collapsed" in show and '".sidebar-collapse-toggle")?.click()' in show
    assert re.search(r"pointer: coarse\) \{\s*\.doc-comment-pin \{.*?width: var\(--target-min\)", LAZY, re.S)


def test_the_find_panel_is_at_the_right_of_the_page():
    block = LAZY.split("inline-size: 27rem", 1)[0].rsplit("{", 1)[1]
    assert re.search(r"inset-inline-start: auto;\s*inset-inline-end: var\(--space-6\)", block)


def test_a_file_with_no_grammar_does_not_wait_for_a_tree():
    """A CSV showed the last document's heading trail for four seconds."""
    wait = _js("documents-commands.js").split("function docOutlineParsePending(", 1)[1].split("\n  }\n", 1)[0]
    assert "language.language" in wait.split("return false", 1)[0]


def test_the_runs_status_is_beside_its_actions():
    assert "head.append(identity, status, actions);" in _js("documents-code-debug.js")


def test_a_grids_columns_are_letters_and_its_switches_show_they_are_on():
    js = _js("documents-csvgrid.js")
    assert '"csv-grid-sort-name", colName(c)' in js and "`${colName(c)}, ${colLabel(c)}`" in js
    grid = (ROOT / "frontend" / "css" / "doc-csv-grid-lazy.css").read_text(encoding="utf-8")
    assert re.search(r'\.csv-grid-act\[aria-pressed="true"\] \{\s*background: var\(--accent-soft\)', grid)


def test_an_html_file_has_one_html_download():
    #: The "Download as .html" row is gone for every type (audit c2), so the file's own download is the only one.
    assert "doc-export-html" not in _js("documents-file-kind.js")


def test_versions_that_open_alike_say_their_opening_once():
    assert re.search(r"entry\.preview === shown\[at - 1\]\?\.preview \? \"\"", _js("documents-history.js"))
