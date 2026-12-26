"""Source text: target sizes are rendered layout pytest cannot measure, so these read the CSS that sets them.

Timeline calendar items and table rows meet the target size (L-ui-modernisation-358).

Measured: `.timeline-cal-item` 188x20 at 1440 and a phone `<tr>` 337x34. The
calendar's row is WCAG 2.2's 24px at every pointer; a table row's cells carry
the list-row step because `min-height` does nothing on a `<tr>`.
"""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "frontend" / "css"


def test_calendar_row_is_24px_at_every_pointer():
    """Calendar row is 24px at every pointer: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    text = (CSS / "timeline-calendar-lazy.css").read_text(encoding="utf-8")
    assert re.search(r"--cal-row:\s*1\.5rem;", text)
    assert "1.25rem" not in text.split(".timeline-cal-head")[0]
    assert "pointer: coarse" not in text.split("loading state")[0].split(".timeline-calendar {")[1][:900]


def test_table_cells_carry_the_row_step():
    """Table cells carry the row step: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    text = (CSS / "06-timeline-dialogs.css").read_text(encoding="utf-8")
    assert re.search(r"\.timeline-row > td \{\s*height: var\(--row-h\);", text)
