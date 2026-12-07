"""Source text: the throw needs a real pointerdown on the companion's SVG face in a browser; the handler order and the focus-return guard are read here.

A press on the companion's face never throws (the owner's log, 2026-12-07: every pointerdown on
`button.nm-buddy-face` with no hover wait pending raised "[(notice && noticed),unpet(...)][0] is not a
function": `notice` was the timer id 0, and `0?.()` calls 0)."""
import re
from pathlib import Path

JS = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "avatars-build.js").read_text(encoding="utf-8")


def test_the_press_handler_calls_only_a_function():
    js = JS
    assert "[notice && noticed, unpet()][0]?.()" not in js
    m = re.search(r'face\.addEventListener\("pointerdown", \(\) => \{(.*?)\n    \}\);', js, re.S)
    assert m, "the companion face's pointerdown handler moved"
    body = m.group(1)
    assert "notice ? noticed : null" in body and body.index("unpet()") < body.index("hello?.()")


def test_a_pointer_opened_viewer_does_not_put_the_focus_ring_back():
    """The owner, 2026-12-07: "there's a bubble just sitting behind atlas" (the face's :focus-visible
    ellipse, drawn when the viewer closed with Escape and script focused the face again)."""
    menu = (Path(__file__).resolve().parents[1] / "frontend" / "js" / "companion-menu.js").read_text(encoding="utf-8")
    assert 'const openerByKey = !!opener?.matches?.(":focus-visible");' in menu
    assert "if (openerByKey && typeof opener.focus" in menu
