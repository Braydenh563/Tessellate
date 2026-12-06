"""A culled topic's box is the stored one on every path (L-mindmap-28).

`mapperf.js` 500/300 measured it: a culled element's `offsetHeight` is its
placeholder's (62), the stored height is what the topic last measured (44),
and the render's size cache holds the stored one while a drag or drop, after
a pointerup emptied the cache, read the element. 299 of 300 cross-links were
then drawn differently by the gesture than by the render. The shape that
keeps them equal: no size read trusts a culled element.
"""

from __future__ import annotations

from tests._app_js import frontend_text

MAP = frontend_text("whiteboard-map.js")


def test_measured_skips_a_culled_element() -> None:
    body = MAP[MAP.index("wbMapNodeSize.measured = (d) => {") :].split("\n};\n", 1)[0]
    assert "wb-culled" in body


def test_index_pass_skips_a_culled_element() -> None:
    body = MAP[MAP.index("function wbIndexMapNodeElements(") :].split("function wbForgetMapNodeSize", 1)[0]
    assert body.count("wb-culled") >= 2, "both the link-ends loop and the whole-board loop"
