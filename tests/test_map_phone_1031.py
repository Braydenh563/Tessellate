"""The mind map at 390px after a template (blind test 1031, item 11).

Measured before: the Trip plan template framed at zoom 0.242 (topic text 17px
drawn at 4px, pills 44x11 under 24px add handles), the boards picker read
"Min..." and the Notes list ended under the floating New note. The browser half
is run by hand against a served build (390x844, touch); these hold the rules.
"""

from tests._app_js import frontend_text
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests._css_paths import FORMER_10, sheets

ROOT = Path(__file__).resolve().parents[1]
WB = frontend_text("whiteboard.js")
MAP = frontend_text("whiteboard-map.js") + frontend_text("whiteboard-map-record.js")  # L-whiteboard-49: the Undo-recorded commands moved to whiteboard-map-record.js
LAZY = (ROOT / "frontend" / "css" / "board-lazy.css").read_text(encoding="utf-8")
RESPONSIVE = sheets(*FORMER_10)

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _scales(width: int) -> dict:
    start = WB.index("const WB_MAP_PHONE_MAX_WIDTH")
    consts = WB[start : WB.index("\n", start) + 1]
    start = WB.index("function wbMapFrameScales(")
    fn = WB[start : WB.index("\n}\n", start) + 3]
    script = consts + fn + f"console.log(JSON.stringify(wbMapFrameScales({{clientWidth: {width}}})));"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def _target(bounds: dict, root: dict, k: float, pad: int, phone: str) -> dict:
    start = WB.index("function wbMapOpenTarget(")
    fn = WB[start : WB.index("\n}\n", start) + 3]
    free = {"left": 0, "top": 0, "right": 372, "bottom": 700}
    script = fn + f"console.log(JSON.stringify(wbMapOpenTarget({json.dumps(bounds)}, {json.dumps(root)}, {json.dumps(free)}, {k}, {pad}, {phone})));"
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def _box(x0: int, y0: int, x1: int, y1: int) -> dict:
    return {"minX": x0, "minY": y0, "maxX": x1, "maxY": y1}


@needs_node
def test_a_phone_opens_a_large_map_at_055():
    # Owner 2026-12-22 (L-mindmap-2191), over the 1:1 of 2026-12-21: at 1:1 a
    # 390 screen showed 1 topic of 26.
    assert _scales(364) == {"open": 0.55, "pad": 16, "phone": True}


@needs_node
def test_a_phone_puts_the_root_at_the_edge_its_branches_grow_from():
    root = _box(0, 0, 200, 44)
    right = _target(_box(0, -700, 900, 800), root, 0.55, 16, "true")
    assert right["x"] == 16  # the root at the left, its branches beside it
    assert abs(right["y"] + 0.55 * 22 - 350) < 1  # and between them
    left = _target(_box(-700, -700, 200, 800), root, 0.55, 16, "true")
    assert abs(left["x"] + 0.55 * 200 - (372 - 16)) < 1
    both = _target(_box(-700, -700, 900, 800), root, 0.55, 16, "true")
    assert abs(both["x"] + 0.55 * 100 - 186) < 1
    down = _target(_box(-500, 0, 700, 900), root, 0.55, 16, "true")
    assert down["y"] == 16 and abs(down["x"] + 0.55 * 100 - 186) < 1


@needs_node
def test_a_wide_canvas_opens_at_1_to_1_from_the_content_edge():
    assert _scales(1200) == {"open": 1, "pad": 64, "phone": False}


def test_the_frame_uses_the_scales_and_a_tidy_that_spills_frames_a_narrow_canvas_the_same_way():
    start = WB.index("function wbFrameMapOnOpen(")
    body = WB[start : WB.index("\n}\n", start)]
    assert "scales.open" in body and "wbZoomToFit({ animate: false, padding: scales.pad })" in body and "scales.min" not in body
    # Review: desktop keeps the plain fit; only a narrow canvas takes the phone
    # frame, through wbFrameSpilledMap (tests/test_polish5_1031.py).
    assert "wbMapSpillsOffCanvas()) wbFrameSpilledMap();" in MAP


def test_the_boards_picker_face_is_the_name_alone():
    """The name had to lose its kind and count on a phone; design-boards 1222 gives every width that face,
    with the kind as the row's icon and the count as a chip that goes first where the name needs the room."""
    assert "opt.textContent = board.title;" in WB
    assert 'opt.dataset.icon = isMap ? "tree-structure" : "squares-four";' in WB
    rule = LAZY[LAZY.index("@media (max-width: 76rem) {\n  #wb-board-count,") :]
    assert "display: none;" in rule[: rule.index("}")]


def test_the_notes_list_ends_above_the_floating_button():
    rule = "padding-bottom: max(var(--scroll-top-clearance), calc(var(--target-min) + var(--space-5) + var(--space-3)));"
    assert rule in RESPONSIVE


@needs_node
def test_a_phone_fits_a_map_that_reads_fitted_and_keeps_a_wide_one_at_1_to_1():
    # L-mindmap-52 (hub decision 2026-12-21): fit on open only a map that stays
    # readable fitted (scale at or over 0.5); a wide template keeps the 1:1 root frame.
    start = WB.index("function wbMapFitsPhone(")
    fn = WB[start : WB.index("\n}\n", start) + 3]
    free = {"left": 0, "top": 0, "right": 372, "bottom": 700}

    def run(width: int, height: int) -> bool:
        script = fn + f"console.log(JSON.stringify(wbMapFitsPhone({{width: {width}, height: {height}}}, {json.dumps(free)}, 16)));"
        return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)

    assert run(400, 300) is True  # 340 / 400 = 0.85
    assert run(1210, 300) is False  # 0.28: a wide template
    assert run(600, 1800) is False  # tall: 668 / 1800 = 0.37


def test_the_phone_frame_fits_only_what_wbmapfitsphone_allows():
    start = WB.index("function wbFrameMapOnOpen(")
    body = WB[start : WB.index("\n}\n", start)]
    assert "scales.phone && wbMapFitsPhone(bounds, wbFreeArea(container), scales.pad)" in body


def test_a_new_map_takes_keyboard_focus_on_its_canvas():
    # L-mindmap-1909: first Tab went to a header button, not the new map.
    boards = frontend_text("whiteboard-boards.js")
    start = boards.index("// Selected, so Tab works on the very first")
    body = boards[start : start + 2200]
    # Through the active board's own instance since 4895e91b69; after the root is selected, so Tab grows from it.
    assert "wbInstances.container()?.focus({ preventScroll: true });" in body
    assert body.index('selectWbItem("object", root.id)') < body.index("wbInstances.container()?.focus(")


def test_the_board_selection_bar_goes_below_when_above_would_lie_on_another_topic():
    # L-mindmap-53: measured at zoom 0.35 with Child 2 edited, above put the bar
    # at 164 to 202 over Child 1 (150 to 170); below it is 228 to 266, overlap 0.
    bar = frontend_text("editor-selection-bar.js")
    assert "above < margin || covers(above) ? range.bottom + gap : above" in bar


def test_the_fold_chevron_names_its_key_beside_tab_and_enter_on_the_strip():
    # L-mindmap-55: C folds, found only in the Keys dialog; Tab and Enter are named on the strip.
    node = frontend_text("whiteboard-map-node.js")
    assert '"Expand this branch (C)" : "Collapse this branch (C)"' in node
    strip = frontend_text("whiteboard-map-strip.js")
    assert "(Tab)" in strip and "(Enter)" in strip


def test_a_map_png_centres_topic_words_in_the_card():
    # L-mindmap-1910: baseline was fixed at 22 in every card; measured 44px card
    # now 26.9 (one 14px line centred), Z 56px card 35.7.
    export = frontend_text("whiteboard-export.js")
    assert "return height / 2 - ((count - 1) * Math.round(size * 1.2)) / 2 + size * 0.35;" in export


def test_a_board_with_no_frames_presents_as_one_slide_and_a_small_phone_slide_hints_to_turn():
    # L-whiteboard-1579 / 1578: measured 1440: 1 step at k 0.83; 390 portrait: k 0.22 and the hint toast.
    present = frontend_text("whiteboard-present.js")
    assert "if (!wbFramesInOrder().length && wbContentBounds())" in present
    assert "Turn your phone sideways to read this slide." in present
    assert "Add a frame first (Insert, Frame, or F)" in present  # an empty board still asks for one
