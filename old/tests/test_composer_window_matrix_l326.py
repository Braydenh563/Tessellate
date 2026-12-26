"""L-chat-326: the window grammar. Each window form that covers 24 November finds the #uni note and quotes no window word as the topic.

Fixed clock: Sunday 6 December 2026, 10:00.
"""

from __future__ import annotations

import re

import pytest

from tests.test_composer_route_688 import _ask
from tests.test_composer_window_topic_l326 import _fixed_now, notebook  # noqa: F401

WINDOWS = [
    "last week", "during last week", "in the week of 23 november",
    "during the week of 23 november", "the week of 23 november", "last month", "in november", "during november",
    "in late november", "in the second half of november",
    "since 20 november", "from 20 november", "between 23 and 27 november", "from 23 to 27 november",
    "from 23 november to 27 november", "12 days ago", "over the last 2 weeks", "in the last 2 weeks",
    "in the past fortnight", "over the past 3 weeks", "in the last month", "this year", "so far this year", "in 2026",
    "over the past month", "in the past 2 weeks", "over the last fortnight",
]
LEAD = ["what did I write about uni {w}", "notes about uni {w}"]


@pytest.mark.usefixtures("notebook")
@pytest.mark.parametrize("window", WINDOWS)
@pytest.mark.parametrize("lead", LEAD)
def test_a_window_form_finds_the_topic_and_quotes_no_window_word(client, lead, window):
    question = lead.format(w=window)
    said = _ask(client, question, history=[])["text"]
    assert "Tutorial" in said and "did not write anything" not in said, (question, said)
    assert not re.search(r"\babout (?:of|during|over|in|the|end|at|from|since|between|last|this)\b", said.lower()), (question, said)


@pytest.mark.usefixtures("notebook")
@pytest.mark.parametrize("window", ["at the end of november", "in the end of november", "towards the end of november", "at end of november"])
def test_end_of_a_month_is_one_window_not_a_topic(client, window):
    said = _ask(client, f"what did I write about uni {window}", history=[])["text"]
    assert "at the end of November" in said and not re.search(r"\bin (?:the )?end\b|\bin towards\b|\bat at\b", said), said


def test_during_last_week_is_the_calendar_week_not_the_rolling_seven_days():
    from datetime import date

    from tessellate.ai import recognise_windows

    assert recognise_windows.span("during last week", date(2026, 12, 6))[:2] == (date(2026, 11, 23), date(2026, 11, 29))
    assert recognise_windows.span("in the last week", date(2026, 12, 6))[:2] == (date(2026, 11, 29), date(2026, 12, 6))
