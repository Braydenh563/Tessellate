"""Source text: focus after a redraw, cell clipping and a kept scroll place need a laid-out page, and the suite has no
browser; each was seen in one by hand (bug hunt, 2026-12-22).

The Timeline's select mode: whole boxes, the focus, and rows that leave with their notes."""

import re
from pathlib import Path

from tests._app_js import frontend_text

SCRUBBER = frontend_text("timeline-scrubber.js")
TIMELINE = frontend_text("timeline.js")
CSS = (Path(__file__).resolve().parents[1] / "frontend/css/06-timeline-dialogs.css").read_text(encoding="utf-8")


def test_the_tick_is_not_cut_by_its_cell():
    """28px of box in a 32px column with 8px of padding a side: 4px of every box was cut off."""
    rule = re.search(r"\.timeline-table td\.timeline-col-select \{([^}]*)\}", CSS).group(1)
    assert "padding-inline: 0;" in rule


def test_select_takes_the_focus_its_menu_held():
    assert 'Promise.resolve(enterSelectMode()).then(() => $("timeline-batch-select-all").focus())' in SCRUBBER


def test_the_rows_follow_the_notes_while_the_timeline_is_on_screen():
    """After "Moved 2 to the bin" the two rows and the count stayed, and Undo changed nothing."""
    at = SCRUBBER.index('appState.subscribe("notes"')
    body = SCRUBBER[at : SCRUBBER.index("  });", at)]
    assert "timelineRenders.quiet = true;" in body and "box.scrollTop = top" in body
    #: Neither a hidden Timeline nor one drawn since the last write asks again, and an open row is left alone.
    assert body.index("timelineRenders.shown ||") < body.index("timelineOpenKey &&") < body.index("renderTimeline()")


def test_a_quiet_redraw_keeps_the_place():
    at = TIMELINE.index("async function renderTimeline()")
    body = TIMELINE[at : TIMELINE.index("\n}\n", at)]
    assert "if (!quiet && !feed.closest" in body
    assert body.count("if (!quiet") == 5 and "if (!quiet) timelineViewWaiting(load);" in body
    assert "if (!quiet) timelineOpenOnNewest();" in body, "opening on the newest moves the place too"
