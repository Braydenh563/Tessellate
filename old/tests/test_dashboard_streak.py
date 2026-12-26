"""The dashboard's streak answers to the same rule as the journal's.

`daily_journal` (api/routes_entries.py) counts a streak back from today and
**allows today to be empty**: someone who wrote every day for nine days and has
not written yet this morning has a streak of nine, not zero. The dashboard
counted its own, three times over (the greeting line, the figures strip, the
Streak widget), each a loop that stopped at the first empty day *including
today*. Measured on a notebook with 22 notes written the evening before: the
figures strip said "0 day streak" at one in the morning, the Streak widget
said "No streak yet", and the journal's own number was 1. One count, one
rule: the server's `run_now` (`ai/stats_widgets.py`), which the greeting, the
widget and the Statistics page all read.
"""

from __future__ import annotations

import re
from datetime import timedelta

import pytest
from tests import _stats_notebook as nb
from tests._app_js import JS_DIR

from tessellate.ai import stats_widgets
from tessellate.core.database import Entry

CASES = [
    # oldest to newest, the last is today
    ([0, 0, 0], 0),
    ([0, 0, 3], 1),
    ([0, 2, 0], 1),  # yesterday counts while today is still empty
    ([1, 2, 3], 3),
    ([1, 2, 0], 2),
    ([1, 0, 0], 0),  # the day before yesterday is too far back
    ([4, 0, 5], 1),
    ([], 0),
]


@pytest.mark.parametrize(("days", "want"), CASES)
def test_the_streak_allows_today_to_be_empty(session, days, want) -> None:
    for ago, many in enumerate(reversed(days)):
        session.add_all(Entry(content=f"note {ago} {n}", tags="[]", created_at=nb._utc(nb.NOW - timedelta(days=ago))) for n in range(many))
    session.commit()
    figures = stats_widgets.widgets(session, nb.NOW)["all"]
    assert figures.get("run_now", {}).get("value", 0) == want


def test_no_call_site_counts_its_own_streak() -> None:
    text = "\n".join(path.read_text(encoding="utf-8") for path in sorted(JS_DIR.glob("dash*.js")))
    loops = re.findall(r"for \(let i = [\w.]+\.length - 1; i >= 0", text)
    assert not loops, "a streak counted by hand again; read `run_now` so the figures and the journal agree"
    # Two since INBOX 436 took the stat strip off the page: the greeting's
    # line (which now also carries the strip's cheer) and the widget.
    assert text.count("all.run_now?.value") >= 2, "the greeting and the widget both read run_now"
