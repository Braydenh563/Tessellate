"""L-whiteboard-134: on touch, one finger pans and a long-press then drag draws the marquee."""

from tests._app_js import all_js_text


def test_long_press_arms_a_touch_marquee():
    js = all_js_text()
    assert "function wbArmLongPress(e)" in js
    assert "wbArmLongPress(e);" in js
    # The zoom's own touchmove is swallowed once the press has held, so the same finger draws.
    # Passive since 70b62b23: stopImmediatePropagation needs no preventDefault, and a passive
    # listener keeps the page's scroll off the main thread.
    assert 'window.addEventListener("touchmove", lp.block, { capture: true, passive: true })' in js
    assert "lp.block = (ev) => ev.stopImmediatePropagation();" in js
    assert "}, 450);" in js


def test_one_finger_on_bare_canvas_still_pans():
    js = all_js_text()
    assert 'if (window.currentTool === "select") return wbIsBareCanvas(event.target);' in js
