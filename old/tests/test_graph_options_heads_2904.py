"""Source text: the panel's buttons and its edges are markup and CSS, measured in a browser only.

L-ui-modernisation-2904 and 2905: the map's Options panel has one help button for its View pickers (the Layout
row's), and in the phone's sheet its content starts where the sheet's own head does."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import index_html_text

HTML = index_html_text()


def test_the_view_section_has_one_help_button_covering_all_four_pickers():
    section = HTML[HTML.index('id="graph-view-section"') : HTML.index('id="graph-toggle-group"')]
    view = section[: section.index('id="graph-show-label"') if 'id="graph-show-label"' in section else len(section)]
    head = view[: view.index('id="graph-layout-help"')]
    assert head.count("data-help-for=") == 1 and 'data-help-for="graph-layout-help"' in head
    box = view[view.index('id="graph-layout-help"') :].split("</div>")[0]
    #: Four rows at most (docs/DESIGN.md, Words), so Colour and Size share one; Match strength has its own line in the Guide.
    for word in ("<b>Layout</b>", "<b>Shape</b>", "<b>Colour, size</b>", "<b>Lines</b>"):
        assert word in box


def test_in_its_sheet_the_panel_has_no_second_inset():
    css = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "graph-lazy.css").read_text(encoding="utf-8")
    rule = css.split(".sheet-card .graph-options .dock-menu-section {", 1)
    assert len(rule) == 2 and "padding-inline: 0;" in rule[1].split("}")[0]
