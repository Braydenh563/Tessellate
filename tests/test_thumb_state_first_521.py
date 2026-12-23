"""Source text: the timing and layout this pins are measured in a browser (the 4x CPU numbers are on the row), and pytest has none, so these pin the script that gives them.

L-general-521: a settled board asks the server whether its thumbnail is current before it draws the export SVG."""
from pathlib import Path

JS = (Path(__file__).resolve().parent.parent / "frontend/js/whiteboard-interchange.js").read_text()


def _flush():
    return JS[JS.index("async function wbThumbFlush("):JS.index("onSurface(\"board\", function wbThumbWatch")]


def test_the_timer_flush_is_the_settled_one():
    assert "setTimeout(() => wbThumbFlush(true), WB_THUMB.delayMs)" in JS


def test_settled_flush_reads_the_state_before_building():
    body = _flush()
    settled = body[body.index("if (settled) {"):body.index('wbBuildExportSvg("board")')]
    assert "state = await asked();" in settled and "/thumbnail/state?look=" in body
    assert "state.stored === state.fp" in settled


def test_a_click_away_still_builds_before_any_await():
    body = _flush()
    # the unsettled path (pointerdown, hidden page) reaches the build with no await before it
    assert "if (settled) {" in body
    assert body.index('wbBuildExportSvg("board")') > body.index("if (settled) {")
    assert "pointerdown" in JS and "wbThumbFlush();" in JS
