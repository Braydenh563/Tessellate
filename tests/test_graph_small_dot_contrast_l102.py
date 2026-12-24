"""L-graph-102: four of seven category fills are under 3:1 on the light map.
A dot large enough for its sprite already has a rim half deeper in its own
colour (audit 1029 G12, 3.97:1 at worst on the light ground), and on the dark
ground every fill holds 3.4:1. The gap was the small flat dot with no rim
(`GC_LOD_PX`): 1,833 of 2,000 notes at fit, the palest at 1.69:1. Its colour
is now eased toward the ink until it holds 3:1 (`gcTess.readable`, whose
numbers `test_graph_minimap_contrast_l103.py` holds)."""

from __future__ import annotations

from tests._js_scope import canvas_text

JS = canvas_text()


def test_the_small_dots_batch_is_filled_with_the_readable_colour() -> None:
    assert "ctx.fillStyle = gcLodInk(s, batch.colour);" in JS
    assert "ctx.fillStyle = batch.colour;" not in JS


def test_the_colour_is_eased_against_the_maps_real_ground_once_per_token_read() -> None:
    body = JS[JS.index("function gcLodInk(s, colour) {") :]
    body = body[: body.index("\n  }\n")]
    assert "tokens.lodInk ||= new Map()" in body
    assert "gcInkFloor(s);" in body, "the ground is the canvas's own, read with the ink floor"
    assert 'gcTess.readable(colour, `rgb(${tokens.ground.join(",")})`, tokens.ink)' in body
