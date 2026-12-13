"""Source text: the capture `input` listener that marks a dialog as typed into reads no style (L-general-510).

LoAF blames this listener (panel-movable.js) for typing frames because CodeMirror's DOM flush runs in the
microtask after the first `input` listener. Its own cost should still be nothing: `isContentEditable` makes
Chrome bring style up to date inside the key, so the element's tag and `contenteditable` attribute decide,
and a dialog already marked is not checked again. The listener measured 0.03 ms a key at 4x CPU before and
after (30 keys into a textarea in a `.modal-overlay`); per-key typing cost in the editor is the same for a
2 KB and a 34 KB document, so the 200 ms frames are CodeMirror's update and paint, not this listener.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOVABLE = (ROOT / "frontend" / "js" / "panel-movable.js").read_text(encoding="utf-8")


def _input_listener() -> str:
    start = MOVABLE.index('window.addEventListener("input",')
    return MOVABLE[start : MOVABLE.index("}, true);", start)]


def test_the_typed_mark_reads_no_style() -> None:
    body = _input_listener()
    assert "isContentEditable" not in body
    assert "contenteditable" in body


def test_a_marked_dialog_is_not_checked_again() -> None:
    body = _input_listener()
    assert re.search(r"if \(!d \|\| d\._typed\) return;", body)
