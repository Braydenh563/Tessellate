"""Source text: the offsets are measured in a browser by the sweeps, so these read the CSS and JS that cause them. Diagram menus at their opener (L-general-85, L-general-84): what `scratchpad/ui-sweeps/menus.js` measured, kept as source facts.

The numbers are in CHANGELOG (the sweep at 1440 and 1024 light, 390 dark); these read the cause.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._css_paths import FORMER_08, sheets

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
CSS = ROOT / "frontend" / "css"


def _js(name: str) -> str:
    return (JS / name).read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert match, selector
    return match.group(1)


def test_a_menu_at_a_point_opens_four_pixels_from_it_not_fourteen():
    """The anchor sat on a text baseline in the host (9.7px under the point) and its padding made it 8px wide."""
    css = (CSS / "02-chat-graph.css").read_text(encoding="utf-8")
    wrap = _rule(css, ".pointer-menu-host > .menu-wrap")
    assert "display: block" in wrap and "line-height: 0" in wrap
    anchor = _rule(css, ".pointer-menu-host > .menu-wrap > .pointer-menu-anchor.pointer-menu-anchor")
    assert "display: block" in anchor and "width: 1px" in anchor and "padding: 0" in anchor


def test_the_shape_and_suggest_menus_hang_from_the_openers_right_edge():
    """`openMenuAtPoint` right-aligns the menu to its point, so the left edge put it a whole menu away from its opener."""
    builder = _js("diagram-builder.js")
    assert "`Shape of ${text}`, r.right, r.bottom, button)" in builder
    assert '"Suggest a diagram", r.right, r.bottom, button)' in builder


def test_a_menu_row_is_not_squeezed_below_its_neighbours_when_the_menu_is_capped():
    css = sheets(*FORMER_08)  # 08-consistency.css was dissolved (UI plan 13b)
    assert "flex-shrink: 0" in _rule(css, ".action-menu > .menu-item,\n.action-menu > .menu-group > .menu-item")


def test_a_drawn_glyph_sits_in_one_cell_the_sweep_reads_as_the_rows_mark():
    for name in ("diagram-library.js", "diagram-joins.js", "diagram-builder.js"):
        assert '"dgm-menu-glyph swatch"' in _js(name), name
    assert "min-block-size: 1rem" in _rule((CSS / "diagram-lazy.css").read_text(encoding="utf-8"), ".dgm-menu-glyph")


def test_the_diagram_menus_past_five_rows_carry_groups():
    assert "group: FAMILY[shape]" in _js("diagram-bar.js")
    assert 'group: i < 2 ? "flow"' in _js("diagram-kindbar.js")
    builder = _js("diagram-builder.js")
    assert "group: diagramOps.FAMILY[shape]" in builder and "openMenuAtPoint(items, `Shape of ${text}`" in builder
    # The export rows are the Save as and Copy as submenus now (diagram-kindbar.js `more`, the owner's five submenus), one group.
    assert _js("diagram-kindbar.js").count('group: "out", items: [item(') == 2


def test_a_row_menu_fills_the_opener_it_has_so_escape_has_somewhere_to_go():
    lib = _js("diagram-library.js")
    body = lib[lib.index("function lazyKebab") : lib.index("function hist")]
    assert "kebabMenu.rows(stub.querySelector" in body
    assert "replaceWith" not in body
