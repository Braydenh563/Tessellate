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


def test_a_map_template_name_takes_two_lines_not_an_ellipsis() -> None:
    """At one line 15 of 27 names were cut mid-word ("Pros and c..."); 0 at two (tmpl.js, 1440)."""
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    rule = _rule(lazy, ".wb-map-template-name")
    assert "-webkit-line-clamp: 2;" in rule and "nowrap" not in rule


def test_the_phone_board_bar_is_one_row_with_present_in_more() -> None:
    """Present's 44px put the bar back to two rows, 104px at 390; 54px in one without it (wbtop2.js)."""
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    start = lazy.index("  .wb-topbar #wb-format-btn,\n  .wb-topbar #wb-present-btn,")
    assert "display: none" in lazy[start : lazy.index("}", start)]
    commands = (JS / "whiteboard-commands.js").read_text(encoding="utf-8")
    assert 'id: "present", group: "View"' in commands and "run: () => wbStartPresenting()" in commands


def test_a_slide_hides_the_sidebar_rail_and_reads_its_page_as_one_phrase() -> None:
    """The rail stayed on every slide; the page number sat 58px from "of 6 · Plan" (presq.js, 1440)."""
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert "#library-view-whiteboard.wb-presenting #wb-sidebar," in lazy
    assert ".wb-present-pick-title {\n  text-align: start;\n}" in lazy


def test_a_slide_drops_a_tool_hint_still_up() -> None:
    """"Tap to select; drag on empty space..." sat 90px over the first slide (ux-auditor, 390)."""
    present = (JS / "whiteboard-present.js").read_text(encoding="utf-8")
    start = present.index("function wbStartPresenting")
    added = present.index('host.classList.add("wb-presenting");', start)
    assert present.index("wbFmtState.hints?.dropToolHints();", added) < present.index("function ", added)
    hints = (JS / "whiteboard-hints.js").read_text(encoding="utf-8")
    body = hints[hints.index("function dropToolHints") :]
    assert "TOOL_HINTS" in body and "dismissToast(note)" in body and "dropToolHints };" in hints


def test_the_phone_template_offer_shows_four_tiles() -> None:
    """A growing X split the space with the tiles: 140px of tiles, two shown; 280px and four after (tmplp.js, 390)."""
    board = (ROOT / "frontend" / "css" / "board-lazy.css").read_text(encoding="utf-8")
    assert "#wb-map-templates-dismiss {\n    order: 1;\n    flex: none;" in board
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert "overflow-wrap: anywhere;" in _rule(lazy, ".wb-map-template-name")


def test_a_phone_library_tick_is_empty_until_pressed() -> None:
    """Without hover the tick is always shown, and its faint hint check read as ticked on every row (blind test, 390)."""
    lazy = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    at = lazy.index(".library-card-tick:not(:checked)::after {")
    assert lazy[lazy.rindex("@media", 0, at) : at].startswith("@media (hover: hover) {\n  ")


def test_a_frameless_board_names_insert_frame_for_a_phone() -> None:
    present = (JS / "whiteboard-present.js").read_text(encoding="utf-8")
    assert "Add a frame first (Insert, Frame, or F)" in present


def test_the_phone_legend_fade_reaches_its_words() -> None:
    """1.1em of a 44px chip row faded only the padding: 7 of 12 entries, 246px in 94, no cue seen (blind test, 390)."""
    lazy = (ROOT / "frontend" / "css" / "graph-lazy.css").read_text(encoding="utf-8")
    keys = lazy[lazy.index("@keyframes legend-fade-chip") :]
    assert keys[: keys.index("\n}\n")].count("calc(var(--target-min) * 0.75)") + keys[: keys.index("\n}\n")].count("var(--target-min) * 0.75") >= 4
    assert "animation-name: legend-fade-chip;" in lazy
