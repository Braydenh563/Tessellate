"""Days written in a month, counted, listed and shared (L-chat-7411)."""

from datetime import datetime

import pytest

from tessellate.ai import query_answer, stats_ask
from tessellate.core import deps
from tessellate.core.database import Entry
from tests._clock import pin_clock

NOW = datetime(2026, 10, 27, 9, 30)

@pytest.fixture
def session(client, app_state, monkeypatch):
    """Five notes on four days of September and one in October, at a pinned clock."""
    pin_clock(monkeypatch, NOW)
    

    held = deps.get_db().session()
    for at, day in enumerate((datetime(2026, 9, 1), datetime(2026, 9, 1), datetime(2026, 9, 3), datetime(2026, 9, 17), datetime(2026, 9, 30), datetime(2026, 10, 5))):
        held.add(Entry(content=f"Garden log {at}", created_at=day.replace(hour=10), updated_at=day.replace(hour=10)))
    held.commit()
    yield held
    held.close()

def _said(session, question, earlier=()):
    got = query_answer.answer(question, session, NOW, earlier)
    return getattr(got, "text", None)

@pytest.mark.parametrize("question", [
    "how many days did I write in september",
    "number of days I wrote in september",
    "days I wrote in september",
    "count the days I wrote in september",
    "how many different days did I write in september",
    "how many days did I take notes in september",
    "how many days was I writing in september",
])
def test_the_days_are_counted(session, question):
    """Every way of asking gives the four days, not the five notes."""
    assert _said(session, question) == "On 4 days, with 5 notes made in September."

@pytest.mark.parametrize(("question", "answer"), [
    ("which days did I write in september", "You wrote on 4 days in September: Tue 1 Sep (2 notes), Thu 3 Sep, Thu 17 Sep and Wed 30 Sep."),
    ("how many days did I not write in september", "You wrote nothing on 26 of the 30 days in September."),
    ("did I write every day in september", "No, you wrote on 4 of the 30 days in September."),
    ("what percentage of days did I write in september", "You wrote on 4 of the 30 days in September, 13%."),
    ("did I journal every day last week", "No, you wrote on none of the 7 days last week."),
])
def test_which_missed_all_and_share(session, question, answer):
    """Listed, missed, yes or no and a share each get their own sentence."""
    assert _said(session, question) == answer

def test_which_days_follows_the_month(session):
    """ "which days" after a count lists that month's days."""
    assert _said(session, "which days", ["how many days did I write in september"]).startswith("You wrote on 4 days in September: ")

def test_the_next_month_keeps_the_shape(session):
    """ "and in october" after a list lists October."""
    assert _said(session, "and in october", ["which days did I write in september"]) == "You wrote on 1 day in October: Mon 5 Oct."

def test_statistics_says_one_note_in_the_singular(session):
    """An average of one reads "1 note", not "1 notes"."""
    got = stats_ask.ask("how often did I write in september", session, NOW, {"features": [], "unused_days": 90})
    assert "1 note a week" in got.text


@pytest.mark.parametrize("question", [
    "which days did I write in september",
    "did I write every day in september",
    "what percentage of days did I write in september",
])
def test_statistics_says_what_chat_says(session, question):
    """The Statistics box gives the same sentence as Chat."""
    got = stats_ask.ask(question, session, NOW, {"features": [], "unused_days": 90})
    assert got.text.startswith(("You wrote on 4", "No, you wrote on 4"))
