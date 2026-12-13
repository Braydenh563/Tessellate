"""Source text: a one-row header is a rendered layout pytest cannot measure, so these read the CSS that sets it.

A phone on its side keeps a one-row header (L-ui-modernisation-363).

Measured at 844x390 with touch: the wrapped tab strip made the header 108px of
a 390px screen; with the strip scrolling under its fade it is 56px.
"""

from tests._app_js import app_js_text


def test_short_coarse_viewport_never_wraps_the_tab_strip():
    """Short coarse viewport never wraps the tab strip: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    js = app_js_text()
    #: From the sync's read half (`tabBarRead`, L-ui-modernisation-396) through its write half.
    start = js.index("function tabBarRead(")
    body = js[start : js.index("\n}\n", js.index("function syncTabOverflowFade(", start))]
    assert 'window.innerHeight < 500 && window.matchMedia("(pointer: coarse)").matches' in body
    assert 'mode === "wrapped" && !low' in body
