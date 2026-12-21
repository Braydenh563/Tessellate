"""A pointer that comes to rest outside the near range is looked at (L-chat-1381)."""

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "frontend" / "js" / "avatars-notice.js"


def test_a_resting_pointer_skips_the_80px_and_wait_throttle():
    text = SRC.read_text(encoding="utf-8")
    assert "function nameMarkBuddyNotice(x, y, now, salient = \"\", rest = false)" in text
    assert "!loud && !near && !rest && t &&" in text


def test_every_pointer_move_arms_one_rest_look():
    text = SRC.read_text(encoding="utf-8")
    assert "clearTimeout(nmb.restTimer);" in text
    assert 'Date.now(), "", true), 350)' in text
