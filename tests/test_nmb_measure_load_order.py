"""Source text: the characters bundle loads without a page error whatever
order its files run in.

`avatars-world.js` runs before `avatars-shape.js` (lazy-entries.js
`characters`), and it wrote `nmb.measure.obstacles` before shape had made
`nmb.measure`: "Cannot set properties of undefined (setting 'obstacles')" at
avatars-world.js:364 on every load of the bundle (seen at 390x844, port 8791,
2026-12-05). Each file now adds to the one `nmb.measure` instead of assuming
or replacing it.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_world_adds_to_measure_without_assuming_it():
    world = frontend_text("avatars-world.js")
    assert "nmb.measure.obstacles =" not in world
    assert "(nmb.measure ||= {}).obstacles = nameMarkBuddyObstacles" in world


def test_shape_keeps_what_world_added():
    shape = frontend_text("avatars-shape.js")
    assert "nmb.measure = {" not in shape
    assert "Object.assign(nmb.measure ||= {}, {" in shape, "shape adds to the measure world may have made"


def test_world_still_runs_before_shape():
    order = frontend_text("lazy-entries.js")
    assert order.index('"/js/avatars-world.js"') < order.index('"/js/avatars-shape.js"')
