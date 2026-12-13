"""Source text: the tour scrolls a control out from under a sticky bar before it judges the step.

CI's toursteps run dropped the Notes tour's Ask step at 390 (4 cards walked of 5): the sweeps before it had left a long
notebook, the page stayed scrolled across the sub-tab switch, and `#question` sat at 87 to 131px under the sticky
`.notes-subtabs` bar, inside the 12px edge band `tourBringIntoView` leaves alone. `tourCovered` read it as covered and
`tourRun` dropped the step. Measured after the fix on the same data: 5 of 5 walked."""

from __future__ import annotations

from tests._app_js import app_js_text


def test_bring_into_view_clears_a_control_from_under_a_bar() -> None:
    text = app_js_text()
    bring = text.split("function tourBringIntoView(el) {")[1].split("function tourClearOfBars")[0]
    assert "tourClearOfBars(el, scroller" in bring
    bars = text.split("function tourClearOfBars(el, scroller) {")[1].split("function tourPosition")[0]
    # Both edges, the tour's own layers skipped, and never by a bar taller than half the window (an overlay).
    assert "scroller.scrollTop -= bar.bottom - box.top + TOUR_EDGE" in bars
    assert "scroller.scrollTop += after.bottom - bar.top + TOUR_EDGE" in bars
    assert "#tour-block, #tour-spot, #tour-card, #toast-box" in bars
    assert bars.count("bar.height < vh / 2") == 2
