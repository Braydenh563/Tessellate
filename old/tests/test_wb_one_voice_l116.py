"""Source text: which calls follow `saveFile`, and which line announces, is read from the sources. L-whiteboard-116.

An export said where the file went (`saveFile`) and then said "Board exported as ..." in a second toast; the GIF
was offered on a board with no pen strokes; Copy, Group, Ungroup and Undo raised a toast for a change the canvas
already shows. One voice each: the export's own, a reason on the disabled GIF button, a live-region line.
"""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend/js"


def test_an_export_is_not_announced_twice():
    export = (JS / "whiteboard-export.js").read_text()
    assert not re.search(r"toast\(`?\"?(Board|Map) exported as", export)
    assert "exported as a GIF" not in (JS / "whiteboard-ink-replay.js").read_text()


def test_gif_is_off_with_a_reason_when_there_are_no_pen_strokes():
    export = (JS / "whiteboard-export.js").read_text()
    assert 'unavailable: () => (wbFmtState.inkReplay?.strokes?.().length ? "" : "Needs pen strokes' in export
    # The formats are a list built once per opening (2026-12-22), so the reason itself turns the row
    # off and stands in it, where it was a hover title alone.
    rows = export.split("function wbExportFormatList(", 1)[1].split("\n  }\n", 1)[0]
    assert 'const why = format.unavailable?.() || "";' in rows and "button.disabled = Boolean(why);" in rows
    assert "if (why) button.title = why;" in rows and "about.textContent = why ?" in rows


def test_copy_group_ungroup_and_undo_use_the_live_region():
    assert 'wbAnnounce("Grouped.")' in (JS / "whiteboard-groups.js").read_text()
    assert 'wbAnnounce("Ungrouped.")' in (JS / "whiteboard-groups.js").read_text()
    assert "wbAnnounce(copied.things" in (JS / "whiteboard-clipboard.js").read_text()
    edit = (JS / "whiteboard-textedit.js").read_text()
    assert "wbAnnounce(step ? `Undone: ${step}`" in edit and "wbAnnounce(step ? `Redone: ${step}`" in edit
