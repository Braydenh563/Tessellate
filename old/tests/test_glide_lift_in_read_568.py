"""A tab strip's glide starts its pseudo-element animation in the observer's read phase (L-general-568).

`animate` on `::before` settles style. In `observeSize`'s write phase the other
writers of the same batch had already dirtied the page, so the glide's
settle paid for their work: 47 to 107 ms forced of the Settings Appearance
press at 4x CPU, 2,000 notes (trace, `draw@shell-reminders.js`). Started
while the page is still clean (the read phase, after layout), it settles
nothing; the `--glide-*` writes stay in the write phase.
"""

from __future__ import annotations

import re

from tests._app_js import frontend_text

JS = frontend_text("js/shell-reminders.js")


def _block(name: str, arg: str) -> str:
    m = re.search(rf"  const {name} = \({arg}\) => \{{(.*?)\n  \}};", JS, re.S)
    assert m, f"{name} is gone from glideStrip"
    return m.group(1)


def test_the_write_phase_draw_starts_no_animation() -> None:
    write = re.search(r"    write: \(seen\) => \{(.*?)\n    \},", JS, re.S)
    assert write and "--glide-" in write.group(1), "the write half is gone from glideStrip"
    assert ".animate(" not in write.group(1)
    assert ".animate(" in _block("measure", "move")


def test_the_observer_animates_while_reading() -> None:
    assert "read: () => measure(glide)," in JS
    #: L-world-class-2442: the direct read-and-write (`place`) is gone; the observer's halves are the only way in.
    assert "draw(measure(" not in JS
