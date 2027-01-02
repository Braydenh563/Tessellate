"""Source text: a listener's options are read in the browser, not asserted by behaviour here.

Wheel and touch listeners say whether they may cancel the gesture (L-general-523).

A non-passive `wheel` or `touchmove` listener makes the compositor wait for the
main thread before it scrolls, so a busy frame (a 4x CPU run measured 100 ms
ones) freezes the scroll under the finger. A listener that never calls
`preventDefault` has no reason to be one: every wheel, touchstart, touchmove and
touchend listener names its `passive` option, and the few that cancel on
purpose (zoom about the pointer, pinch, the page's own ctrl-wheel zoom) are
counted per file below. The counts only go down: one that stops cancelling
becomes passive and leaves the table. No clock is read; this reads source text.
"""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"
TYPES = re.compile(r'"(wheel|touchstart|touchmove|touchend)"')
CALL = re.compile(r"addEventListener\(\s*(?:\"(?:wheel|touchstart|touchmove|touchend)\"|type|kind|name)\s*,")

#: Each of these calls `preventDefault` in the handler, so it cannot be passive.
CANCELLING = {
    "avatars-build.js": 1,
    "chat-progress.js": 2,
    "dash-art-move.js": 1,  # a wheel over the larger sky zooms it, and the page stays where it is
    "diagram-view.js": 1,
    "documents-focus.js": 1,
    "documents-graph.js": 1,
    "graph-canvas-card.js": 1,  # the hover card forwards a wheel to the canvas zoom and keeps the page still under it
    "graph.js": 2,
    "library-ocr-wire.js": 2,
    "lightbox-doc.js": 1,  # two fingers on a PDF zoom its pages, not the whole app; one finger is left to scroll
    "lightbox-view.js": 1,
    "math-editor.js": 1,
    "obj-drag.js": 1,
    "screensaver-control.js": 1,  # the press or scroll that ends the screensaver is taken, never passed to the page under it
    "settings-pane-tools.js": 1,  # a wheel over a pane's jump row scrolls the row, and the page once the row is at its end
    "tab-order.js": 1,  # a held finger moving a main tab is a drag, not a scroll of the strip; it cancels only then
    "timeline-scrubber.js": 1,
    "whiteboard-export-more.js": 1,
    "whiteboard-pan.js": 2,
}


def _spans():
    for path in sorted(JS.glob("*.js")):
        text = path.read_text(encoding="utf-8")
        for m in CALL.finditer(text):
            if not TYPES.search(m.group(0)) and not TYPES.search(text[max(0, m.start() - 200) : m.start()]):
                continue
            depth, i = 0, m.start() + len("addEventListener")
            for j in range(i, len(text)):
                depth += {"(": 1, ")": -1}.get(text[j], 0)
                if depth == 0:
                    break
            yield path.name, text.count("\n", 0, m.start()) + 1, text[m.start() : j]


def test_every_wheel_and_touch_listener_names_passive() -> None:
    bare = [f"{name}:{line}" for name, line, span in _spans() if "passive" not in span]
    assert not bare, f"add `{{ passive: true }}` (or false, if it cancels): {bare}"


def test_cancelling_listeners_are_the_counted_few() -> None:
    now: dict[str, int] = {}
    for path in JS.glob("*.js"):
        n = path.read_text(encoding="utf-8").count("passive: false")
        if n:
            now[path.name] = n
    more = {k: v for k, v in now.items() if v > CANCELLING.get(k, 0)}
    fewer = {k: v for k, v in CANCELLING.items() if now.get(k, 0) < v}
    assert not more, f"a new non-passive listener (does it need to cancel?): {more}"
    assert not fewer, f"fewer than the table: lower it: {fewer}"
