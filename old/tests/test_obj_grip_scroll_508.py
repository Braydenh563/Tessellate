"""The hover grip's rest ends after a frame, never on a page that scrolled meanwhile, and hit tests the top only (L-general-508).

Measured (4x CPU, 202 notes, Cards, a 30-step wheel of 400 px, the agent's `efp.js`, three interleaved runs each):
`show` ran 19 to 24 times, each a forced layout of the rows the window had just built (`getBoundingClientRect`,
125 to 344 ms a wheel) and a whole-stack hit test (`elementsFromPoint`, 250 to 424 ms). The card under a resting
pointer had moved by the time the 90 ms rest ended, so the grip was placed and hidden again by the next scroll.
After: 3 to 79 ms forced and 5 to 12 single hit tests, 29 to 89 ms. Source text, because these are timings.
"""

from tests._app_js import frontend_text

JS = frontend_text("js/obj-drag.js")


def _between(head: str, tail: str) -> str:
    return JS.split(head, 1)[1].split(tail, 1)[0]


def test_the_rest_ends_after_a_frame_and_not_after_a_scroll() -> None:
    look = _between("const look = () => {", "//: Nor for a card that scrolled")
    assert "afterFrames(" in look, "the rest's end reads boxes, so it waits for the frame as `look` does"
    assert "performance.now() - scrolledAt >= 200 && showNext()" in look, "a scroll moved the card from under the pointer"
    assert "rested === id && (rested = setTimeout(" in look, "a hide during the frame's wait cancels the show"


def test_every_clear_forgets_the_pending_rest() -> None:
    assert JS.count("clearTimeout(rested)") == JS.count("rested = clearTimeout(rested)")


def test_the_hit_test_stops_at_the_top_element() -> None:
    show = _between("function show(next) {", 'grip.classList.add("is-on")')
    assert "const under = objTopAt(" in show
    top = _between("function objTopAt(x, y, skip) {", "\n  }\n")
    assert "document.elementFromPoint(x, y)" in top
    assert "skip.contains(hit) ? document.elementsFromPoint(x, y)" in top, "the whole stack only when the grip is on top"
