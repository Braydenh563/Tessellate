from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "frontend" / "js" / "whiteboard-interchange.js"


def test_the_settled_thumbnail_draw_waits_for_an_idle_slice():
    text = SRC.read_text()
    body = text[text.index("async function wbThumbFlush("):]
    body = body[: body.index("clearTimeout(wbThumbState.timer);")]
    assert "settled && typeof requestIdleCallback" in body
    assert "timeout: 2000" in body


def test_a_click_away_still_flushes_synchronously():
    text = SRC.read_text()
    assert "!container.contains(event.target)) wbThumbFlush();" in text
