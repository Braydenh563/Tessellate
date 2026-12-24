"""Source text: wrapping, caret and the save mark need the running app to measure, so this pins the source. L-documents-241 and 247: the typing basics, pinned at the source (measured in the app:
a wrapped bullet's words and the first line's words both start at 466 px; the save mark
reads "Saved 11:30 AM")."""

from __future__ import annotations

import re
from pathlib import Path

JS = Path("frontend/js")


def test_a_raw_list_marker_keeps_the_hanging_indent_box() -> None:
    src = (JS / "documents-cm.js").read_text(encoding="utf-8")
    raw = src.split('Decoration.mark({ class: "cm-md-li-mark cm-md-li-num" }).range(from, to + (doc.sliceString(to, to + 1) === " " ? 1 : 0))')
    assert len(raw) == 2, "the caret's own marker row must take the 1.6em number box with its space"


def test_every_save_stamps_its_time() -> None:
    saved = 0
    for path in JS.glob("documents-*.js"):
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r'\$\("doc-saved"\)\.textContent = "Saved"; docStampSaved\(\);', text):
            saved += 1
    total = sum(p.read_text(encoding="utf-8").count('$("doc-saved").textContent = "Saved";') for p in JS.glob("documents-*.js"))
    assert saved == total >= 7


def test_the_time_is_drawn_from_data_at_and_goes_with_the_next_edit() -> None:
    css = Path("frontend/css/library-lazy.css").read_text(encoding="utf-8")
    assert re.search(r'\.doc-saved\[data-at\]::after\s*\{\s*content:\s*" "\s*attr\(data-at\)', css)
    status = (JS / "documents-scroll-status.js").read_text(encoding="utf-8")
    assert 'if (text !== "Saved") delete el.dataset.at;' in status
