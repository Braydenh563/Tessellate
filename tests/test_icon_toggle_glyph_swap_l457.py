"""Source text: LEDGER L457, "Give icon toggles (map toggles, ask-time-travel,
ocr-zoom-fit) a glyph swap, not just pressed fill" (owner B58: "clicking an icon
button to toggle smth doesn't change the icon's look so it is hard to tell if it
worked or not")."""

import re

from tests._app_js import frontend_text


def _near(name: str, anchor: str, span: int = 1600) -> str:
    js = frontend_text(name)
    i = js.index(anchor)
    return js[i : i + span]


def test_the_map_core_toggle_swaps_its_crown():
    body = _near("whiteboard-map.js", '["wb-map-core", data.core')
    assert "ph-crown" in body and "ph-crown-simple" in body


def test_the_map_line_choices_say_which_one_is_on():
    """The dashed and arrowhead toggles became drawings of each line (L-mindmap-8501): the one that is on is filled
    and pressed, so there is no glyph left to swap."""
    strip = frontend_text("whiteboard-map-strip.js")
    assert '"wb-map-edge-arrow": { off: "svg:line", on: "svg:line-arrow" }' in strip
    assert 'dashed: "svg:line-dashed"' in strip
    assert 'button.setAttribute("aria-pressed", showsThis ? "true" : "false")' in strip


def test_ask_time_travel_swaps_to_a_calendar_while_open():
    body = _near("gesture-kit.js", "function showAskAsOf(on)")  # moved from capture-ask.js
    assert re.search(r'on \? "ph ph-calendar-check" : "ph ph-calendar-blank"', body)


def test_ocr_fit_swaps_between_in_and_out():
    body = _near("library.js", "function ocrSyncZoomButtons()")
    assert re.search(r'toPage \? "ph ph-arrows-in" : "ph ph-arrows-horizontal"', body)
