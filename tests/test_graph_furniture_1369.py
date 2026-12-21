"""Source text: sizes and pixels are measured in a browser (S/sw/gbase.js, lgap.js at 1440 and 390, 40 and 500 notes);
this pins the rules (L-ui-modernisation-1369, the owner 2026-12-21: a large legend, heavy label plates).

Measured: legend row 1248x77 (two rows) to 1239x42 (one row, the zoom strip's height and bottom line) at 1440 with ten
categories; label plate (31, 32, 32) on a (49, 51, 59) ground at 0.88; two pairs of phone names 0.2px apart to 2.4px.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
JS = ROOT / "frontend" / "js"


def _rule(css: str, head: str) -> str:
    return css.split("\n" + head + " {", 1)[1].split("}", 1)[0]


def test_the_legend_row_is_the_zoom_strips_furniture() -> None:
    row = _rule(CSS, ".graph-legend-row")
    assert "border: 1px solid var(--glass-border);" in row and "border-radius: var(--radius-md);" in row
    assert "padding: var(--space-1);" in row
    chip = _rule(CSS, ".graph-legend-row .legend-item")
    assert "min-height: max(var(--control-h-lg), var(--target-min));" in chip
    zoom = _rule(CSS, ".graph-zoom")
    assert "right: var(--space-3);" in zoom and "bottom: var(--space-3);" in zoom


def test_a_legend_chip_has_no_extra_margin() -> None:
    assert not re.search(r"\n\.legend-item \{\s*margin-right", CSS)


def test_a_label_plate_is_a_quiet_gap_not_a_block() -> None:
    text = (JS / "graph-canvas-overlays.js").read_text(encoding="utf-8")
    assert "ctx.globalAlpha = 0.6 * a;" in text and "0.88 * a" not in text


def test_two_placed_names_keep_a_gap() -> None:
    text = (JS / "graph-canvas.js").read_text(encoding="utf-8")
    assert "const gap = list === placed ? (box.bottom - box.top) / 8 : 0;" in text and "box.right + gap > other.left" in text


def test_a_redundant_minimap_is_gone_until_hovered() -> None:
    assert "opacity: 0;" in _rule(CSS, ".graph-minimap-redundant:not(:hover):not(:focus-within)")


def test_every_automatic_colour_on_the_map_and_a_board_map_is_the_category_ring() -> None:
    """Topic colours were Tableau ten then Set3 at 78%: 1.06:1 at worst on the light ground, 3.71 on the ring (gclus.js, 500 notes)."""
    render = (JS / "graph-render.js").read_text(encoding="utf-8")
    assert "return categoryRing(Math.min(Math.max(n, 6), 24));" in render
    legend = (JS / "graph-canvas-legend.js").read_text(encoding="utf-8")
    assert "graphCalmScheme(domain.length)" in legend
    look = (JS / "whiteboard-map-look.js").read_text(encoding="utf-8")
    assert look.count("wbMapCategoryColour(name) || quiet") == 2 and "return categoryDotColour(name);" in look
