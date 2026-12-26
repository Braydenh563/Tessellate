"""Source text: the 24px hit area is a CSS rule on ::after that exists only in the stylesheet; no layout engine runs in pytest.

L-world-class-899: the task box (17px) and the note mark (16px) carry a 24px hit area on `::after`.
L-ui-modernisation-442: the area holds its floor on screen at any zoom (the sweep measured 12px at a 48% fit,
9px at a phone's 33%), so the reach reads the board's inverse zoom, which the zoom sheet must write on the marks.
L-mindmap-6600: the link mark (16px, the one mark with no area) joins the same three rules.
"""

import re
from pathlib import Path

VIEW_JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "whiteboard-view.js").read_text(encoding="utf-8")

LAZY = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    start = LAZY.index(selector + " {")
    return LAZY[start : LAZY.index("}", start)]


def test_task_and_note_marks_hold_a_24px_centred_hit_area_inside_the_gap_to_the_text():
    rule = _rule(".wb-map-task::after,\n.wb-map-link::after,\n.wb-map-note::after")
    assert "content: \"\"" in rule and "position: absolute" in rule
    # 4px past every side: 17px and 16px marks become 25px and 24px targets, reach under the 6px cap.
    # The one `inset` is the zoom-aware rule's, whose floor is that 4px.
    assert "inset: min(-4px," in _reach_rules()[0]
    # The anchor: the button is the containing block, so the area follows the mark.
    assert "position: relative" in _rule(".wb-map-task")
    assert "position: relative" in _rule(".wb-map-note,\n.wb-map-audio")
    # Reach is 4px, under the 6px cap and under the 8px gap to the text.
    gap = re.search(r"--space-3: calc\((\d+(?:\.\d+)?)rem", (Path(__file__).resolve().parents[1] / "frontend/css/00-tokens-shell.css").read_text())
    assert float(gap.group(1)) * 16 >= 6 + 2


def _reach_rules() -> tuple[str, str]:
    """The zoom-aware reach after the 4px rule, and its coarse twin."""
    fine = LAZY[LAZY.index(".wb-map-task::after,\n.wb-map-link::after,\n.wb-map-note::after {\n  inset: min(") :]
    coarse = LAZY[LAZY.index("@media (pointer: coarse) {\n  .wb-map-task::after,\n  .wb-map-link::after,\n  .wb-map-note::after {") :]
    return fine[: fine.index("}")], coarse[: coarse.index("}")]


def _screen_span(rule: str, zoom: float, mark: float = 16) -> float:
    """The `::after` across on screen from the rule's own numbers: max(mark + 8, min(floor / zoom, cap)) * zoom."""
    floor, cap = map(float, re.search(r"min\((\d+)px \* var\(--wb-inv-zoom\), (\d+)px\)", rule).groups())
    assert "inset: min(-4px, calc(50% - min(" in rule
    return max(mark + 8, min(floor / zoom, cap)) * zoom


def test_task_and_note_reach_holds_its_floor_on_screen_at_fit_zoom():
    fine, coarse = _reach_rules()
    # The zoom sheet writes `--wb-inv-zoom` only on the selectors it names; unnamed, the marks keep the root's 1.
    grips = re.search(r"const WB_INV_ZOOM_GRIPS = \[(.*?)\];", VIEW_JS, re.S).group(1)
    assert '".wb-map-task::after"' in grips and '".wb-map-note::after"' in grips and '".wb-map-link::after"' in grips
    # An embed's rule names a pseudo-element outside `:is()`, which would drop it.
    assert 'sel.includes("::")' in VIEW_JS
    # The floor on screen at the fits measured (64% the audit, 48% at 1440, 33% at 390) and at 100% and 200%.
    for zoom in (0.33, 0.48, 0.64, 1, 2):
        assert _screen_span(fine, zoom) >= 24 - 0.5
    for zoom in (0.48, 0.64, 1, 2):
        assert _screen_span(coarse, zoom) >= 44 - 0.5
    # Below that the cap keeps it under two pitches of a Compact map (60 board px), clear of a neighbour's glyph.
    assert _screen_span(coarse, 0.33) / 0.33 < 2 * 60 - 16
