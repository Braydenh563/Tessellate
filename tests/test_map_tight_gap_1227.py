"""A compact calm map's levels are 34 board pixels apart, narrower on screen than the topic's + and link buttons below
about 80% zoom: they lay over the neighbour (L-mindmap-10800)."""

import pytest

from tests._js_run import function, run

STANDS = """
const set = {};
const el = { toggleAttribute: (name, on) => { set[name] = on; } };
"""


@pytest.mark.parametrize(
    ("gap", "zoom", "far", "tight"),
    [(34, 1.0, False, False), (34, 0.75, True, False), (34, 0.25, True, True), (46, 0.5, True, False), (46, 0.7, False, False)],
)
def test_the_buttons_step_back_when_the_gap_is_too_narrow(gap, zoom, far, tight):
    stands = STANDS + f"const wbIsMap = () => true; const wbMapSpacing = () => 0.6; wbMapSpacing.gap = () => {gap}; const window = {{ wbIsMap }};"
    got = run(function("whiteboard-view.js", "wbMarkZoomFar"), stands, f"wbMarkZoomFar(el, {1 / zoom}); return set;")
    assert got == {"data-wb-zoom-far": far, "data-wb-map-tight": tight}


def test_a_finger_needs_more_room():
    stands = STANDS + "const wbIsMap = () => true; const wbMapSpacing = () => 0.6; wbMapSpacing.gap = () => 34; const window = { wbIsMap, matchMedia: () => ({ matches: true }) };"
    got = run(function("whiteboard-view.js", "wbMarkZoomFar"), stands, "wbMarkZoomFar(el, 1); return set;")
    assert got["data-wb-zoom-far"] is True


def test_normal_spacing_keeps_the_half_zoom_rule():
    stands = STANDS + "const wbIsMap = () => true; const wbMapSpacing = () => 1; const window = { wbIsMap, matchMedia: () => ({ matches: true }) };"
    got = run(function("whiteboard-view.js", "wbMarkZoomFar"), stands, "wbMarkZoomFar(el, 2); return set;")
    assert got == {"data-wb-zoom-far": False, "data-wb-map-tight": False}
