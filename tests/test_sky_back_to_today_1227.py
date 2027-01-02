"""Source text: the constellation's time row is built in the browser, so this reads that it has a way back to today.

Tester 2026-12-27: once the slider was on a past day, only dragging it to the far end returned.
"""

from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "dash-art-view.js").read_text()


def test_one_press_returns_to_today():
    assert 'smallButton("ph:arrow-line-right Today"' in JS and "state.days.go(state.days.last)" in JS
    assert "back.disabled = days.at === null;" in JS
    assert "row.append(play, range, said, back)" in JS
