"""INBOX 1319: "Ask about your statistics", answered from the counts with no
model (ai/stats_ask.py). Exact, like the page: every figure is a count of rows."""

from __future__ import annotations

import re
import json
from datetime import datetime, timezone

import pytest

from tessellate.ai import stats_ask
from tessellate.core import deps
from tessellate.core.database import Entry, Reminder
from tests._clock import pin_clock

#: A Wednesday in the middle of October.
NOW = datetime(2026, 10, 14, 15, 0, tzinfo=timezone.utc)
USAGE = {
    "features": [
        {"name": "tab:notes", "count": 9},
        {"name": "cmd:open-settings", "count": 3},
        {"name": "tab:chat", "count": 2},
    ],
    "unused_days": 90,
}


def _day(month: int, day: int) -> datetime:
    return datetime(2026, month, day, 11, 0, tzinfo=timezone.utc)


@pytest.fixture
def seeded(client):
    with deps.get_db().session() as session:
        rows = [(7, 1, "travel"), (7, 9, "travel"), (7, 20, "travel"), (7, 28, "work")]
        rows += [(9, 3, "work"), (9, 4, "work"), (9, 9, "idea"), (9, 20, "idea"), (9, 25, "idea")]
        rows += [(10, 2, "work"), (10, 5, "work"), (10, 12, "idea"), (10, 13, "idea")]
        for month, day, tag in rows:
            session.add(Entry(content="one two three", tags=json.dumps([tag]), created_at=_day(month, day)))
        session.add(Reminder(text="done one", due_at=NOW, done=True, done_at=_day(10, 13)))
        session.commit()
        yield session


def _ask(session, question):
    return stats_ask.ask(question, session, NOW, USAGE)


def test_a_count_in_a_named_month_is_that_months(seeded):
    answer = _ask(seeded, "how many notes did I write in July")
    assert answer.kind == "table" and "4 notes" in answer.text and "in July" in answer.text  # this year's own month, so no year is said
    assert "5 notes" in _ask(seeded, "how many notes did I make last month").text
    assert "4 notes" in _ask(seeded, "how many notes this month").text


def test_what_you_use_most_comes_from_the_ledger(seeded):
    answer = _ask(seeded, "what do I use most")
    assert answer.kind == "usage"
    assert "Notes tab" in answer.text and "9" in answer.text and "open settings" in answer.text
    assert [fact["count"] for fact in answer.facts] == [9, 3, 2]


def test_writing_more_than_last_month_compares_the_same_days(seeded):
    answer = _ask(seeded, "am I writing more than last month")
    assert answer.kind == "compare"
    #: 4 notes by the 14th of October against 3 by the 14th of September.
    assert "4 notes" in answer.text and "against 3 in the same days in September" in answer.text and "more" in answer.text
    assert "5 in all of September" in answer.text
    assert answer.facts[0]["count"] == 4 and answer.facts[1]["count"] == 3


def test_a_month_summary_has_notes_words_top_tag_and_reminders(seeded):
    #: G9 (1110): the top-tag clause needs three notes, so one more "work" note is added here.
    seeded.add(Entry(content="one two three", tags=json.dumps(["work"]), created_at=_day(10, 6)))
    seeded.commit()
    answer = _ask(seeded, "summarise my month")
    assert answer.kind == "summary"
    assert "5 notes" in answer.text and "15 words" in answer.text
    assert "1 reminder finished" in answer.text
    assert "Most used tag: work (3 notes)" in answer.text


def test_the_week_can_be_asked_too(seeded):
    answer = _ask(seeded, "summarise my week")
    assert answer.kind == "summary" and "2 notes" in answer.text
    assert "this week" in _ask(seeded, "am I writing more than last week").text.lower()


def test_other_notebook_questions_fall_to_the_chat_composer(seeded):
    assert "13 notes" in _ask(seeded, "how many notes do I have").text
    top = _ask(seeded, "what are my most common tags")
    assert "work" in top.text and "idea" in top.text


def test_a_question_it_cannot_count_says_what_it_can(seeded):
    answer = _ask(seeded, "what is the capital of France")
    assert answer.kind == "none" and "summarise my month" in answer.text.lower()


def test_the_route_answers_in_one_call(client):
    client.post("/entries", json={"content": "hello there"})
    body = client.post("/statistics/ask", json={"question": "how many notes do I have"}).json()
    #: The page draws what an answer opens, its chart, what to ask next, and hands `asked` back with a follow-on.
    assert set(body) == {"kind", "text", "facts", "value", "opens", "chart", "next", "asked", "by", "note", "things"} and "1 note" in body["text"]
    blank = client.post("/statistics/ask", json={"question": ""})
    assert blank.status_code == 422


def test_the_page_has_the_box_and_posts_to_the_route():
    """The starters are this notebook's own now, from the server (test_stats_page_1222.py presses each)."""
    from pathlib import Path

    js = Path(__file__).resolve().parent.parent / "frontend" / "js"
    box = (js / "statistics-ask.js").read_text(encoding="utf-8")
    assert "/statistics/ask" in box and 'id: "stats-ask-input"' in box and "Ask about your statistics" in box
    assert "question: text, before" in box
    page = (js / "statistics.js").read_text(encoding="utf-8")
    assert "statsCard.askBox(open)" in page and "page.ask.starters(data.ask)" in page


def _titled(session):
    session.add(Entry(content="Trip plan. Flights next.", created_at=datetime(2026, 6, 2, 23, 30, tzinfo=timezone.utc)))
    session.add(Entry(content="Binned", deleted_at=datetime(2026, 1, 1), created_at=datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)))
    session.add(Entry(content="Private", is_private=True, created_at=datetime(2026, 2, 1, 9, 0, tzinfo=timezone.utc)))
    session.commit()


@pytest.mark.parametrize(
    "question",
    [
        "when did I write my first note ion this notebook?",
        "when was my first note",
        "what is my oldest note",
        "earliest note",
        "when did I start",
    ],
)
def test_first_note_is_answered_with_its_date_and_title(seeded, question):
    _titled(seeded)
    answer = _ask(seeded, question)
    #: "when did I start" is the counting reader's "first", the others `note_order`'s; the date and title are what is asked for.
    assert answer.kind in ("first-note", "first", "table")
    assert "2 June" in answer.text and "Trip plan." in answer.text
    assert "can count" not in answer.text


@pytest.mark.parametrize("question", ["what is my newest note", "latest note", "when did I last write a note", "my most recent note"])
def test_newest_note_is_answered_with_its_date_and_title(seeded, question):
    answer = _ask(seeded, question)
    assert answer.kind in ("latest-note", "last", "table")
    assert "13 October" in answer.text and "one two three" in answer.text


def test_first_note_with_no_notes_says_so(client):
    with deps.get_db().session() as session:
        answer = _ask(session, "when did I write my first note")
    assert answer.kind == "first-note" and "no notes yet" in answer.text.lower()


def test_overdue_and_done_reminders_are_counted_as_asked_not_as_the_open_total(seeded, monkeypatch):
    # Audit 1031 Z8: "how many reminders are overdue" was answered "You have 14 open reminders."
    from datetime import timedelta


    pin_clock(monkeypatch, NOW)
    for text, due in (("late one", NOW - timedelta(days=2)), ("today", NOW + timedelta(hours=3)), ("later", NOW + timedelta(days=30))):
        seeded.add(Reminder(text=text, due_at=due, done=False))
    seeded.commit()
    overdue = _ask(seeded, "how many reminders are overdue")
    assert overdue.kind == "table" and overdue.text == "You have 1 overdue reminder."
    assert [(fact["label"], fact["count"]) for fact in overdue.facts] == [("overdue reminders", 1)]
    assert _ask(seeded, "how many reminders have I completed").text == "You have 1 finished reminder."
    assert _ask(seeded, "how many reminders do I have").text.startswith("You have 3 open reminders")
    assert _ask(seeded, "how many reminders are due today").text.startswith("You have 2 reminders due today. 1 is open")  # the seed's ticked one is of today too


def test_no_overdue_reminders_is_said_so(seeded, monkeypatch):
    pin_clock(monkeypatch, NOW)
    assert _ask(seeded, "how many reminders are overdue").text == "You have no overdue reminders."


def test_a_count_over_a_past_window_is_in_the_past_tense(seeded, monkeypatch):
    # Audit 1031 Z8: "You have written no notes last week." A window still running keeps "have written".
    from tessellate.ai import notebook_stats

    pin_clock(monkeypatch, NOW)
    assert notebook_stats.answer("how many notes did I write last week", seeded).text.startswith("You wrote ")
    assert notebook_stats.answer("how many notes did I write today", seeded).text.startswith("You have written ")


# --- Composer audit 2, G9 (1110) ---

_VERDICTS = ("Yes", "Not so far", "About the same")


def test_a_tag_noun_beats_the_usage_verb(seeded):
    answer = _ask(seeded, "what's my most used tag")
    assert answer.kind != "usage"
    assert "Nothing is counted" not in answer.text


@pytest.mark.parametrize(
    "question,needle",
    [
        ("how many links", "link"),
        ("how many orphans", "no link"),
        ("what's my streak", "streak"),
        ("average words per note", "3 words"),
        ("what's my busiest day", "13 of them have 1 note each"),
        ("did I write yesterday", "yesterday"),
        ("what haven't I used", "chat"),
    ],
)
def test_page_figures_are_answered_not_the_capability_line(seeded, question, needle):
    answer = stats_ask.ask(question, seeded, NOW, {**USAGE, "unused": ["tab:chat", "tab:maps"]})
    assert answer.kind != "none", answer.text
    assert needle in answer.text.lower()


def test_a_comparison_leads_with_yes_or_no_only_when_asked_so(seeded):
    assert not _ask(seeded, "compare this month to last month").text.startswith(_VERDICTS)
    assert not _ask(seeded, "this week vs last week").text.startswith(_VERDICTS)
    assert _ask(seeded, "am I writing more than last month").text.startswith(_VERDICTS)


def test_the_summary_gap_names_notes_and_skips_a_single_use_tag(seeded):
    text = _ask(seeded, "summarise my month").text
    assert "1 note more than in the same days in September" in text
    assert "(1 note)" not in _ask(seeded, "summarise my week").text


# --- L92 (G9): the week answers use the same point of last week, as the month ones do ---


def test_the_week_comparison_is_through_the_same_day_of_last_week(seeded):
    #: Wed 14 Oct: this week is Mon 12 to Wed 14 (2 notes). Last week already has
    #: Mon 5; with Tue 6, Wed 7 and Fri 9 added it has 3 by Wed 7 and 4 in all.
    for day in (6, 7, 9):
        seeded.add(Entry(content="one two three", tags=json.dumps(["idea"]), created_at=_day(10, day)))
    seeded.commit()
    text = _ask(seeded, "this week vs last week").text
    assert "3 in the same days last week" in text and "4 in all of last week" in text
    assert "1 fewer" in text


def test_the_week_summary_names_a_tag_used_three_times(seeded):
    for day in (12, 13, 14):
        seeded.add(Entry(content="one two three", tags=json.dumps(["garden"]), created_at=_day(10, day)))
    seeded.commit()
    assert "Most used tag: garden (3 notes)" in _ask(seeded, "summarise my week").text


@pytest.mark.parametrize(
    "now, question, said",
    [
        (datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc), "how many notes did I write this month", "December 2026"),
        (datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc), "how many notes did I write in December", "December 2026"),
        (datetime(2026, 12, 22, 15, 0, tzinfo=timezone.utc), "how many notes did I write last December", "December 2025"),
        (datetime(2027, 1, 5, 15, 0, tzinfo=timezone.utc), "how many notes did I write last month", "December 2026"),
    ],
)
def test_december_is_counted_not_a_server_error(seeded, now, question, said):
    """Audit b3 and c3: `_next_month` asked for month 13 on every December question."""
    answer = stats_ask.ask(question, seeded, now, USAGE)
    #: The month still going is "this month"; its days say which one it is.
    assert answer.kind == "table" and any(way in answer.text for way in (said, "this month", "in December."))
    first = datetime.strptime(said, "%B %Y").date().isoformat()
    assert answer.facts[0]["opens"]["from"] == first


def test_missed_reminders_are_the_overdue_ones(seeded):
    """Audit c3: "did I miss any reminders" answered with how many are open."""
    seeded.add(Reminder(text="later", due_at=datetime(2026, 10, 20, 9, 0, tzinfo=timezone.utc)))
    seeded.commit()
    for question in ("did I miss any reminders", "how many reminders did I miss", "do I have overdue reminders"):
        answer = _ask(seeded, question)
        assert answer.kind in ("count", "table") and answer.value == 0, (question, answer.text)
        assert "no overdue reminders" in answer.text
    seeded.add(Reminder(text="Ring the tiler", due_at=datetime(2026, 10, 1, 9, 0, tzinfo=timezone.utc)))
    seeded.commit()
    answer = _ask(seeded, "did I miss any reminders")
    assert answer.text == "Yes: you have 1 overdue reminder.", answer.text


def test_a_words_question_for_a_period_counts_words(seeded):
    """Audit a3 and b3: "how many words did I write this week" said a number of notes."""
    for question in ("how many words did I write this week", "how many words have I written this week"):
        answer = _ask(seeded, question)
        #: Two notes this week (12 and 13 October), three words each.
        assert "6 words" in answer.text and "2 notes" in answer.text, (question, answer.text)


def test_no_internal_key_and_thousands_are_separated(seeded):
    """Audit a3: "home:tab:graph (7)" and "1033 words" beside the table's "1,033"."""
    usage = {"features": [{"name": "tab:documents", "count": 1100}, {"name": "home:tab:graph", "count": 7}]}
    text = stats_ask.ask("what do I use most", seeded, NOW, usage).text
    assert "1,100" in text and ":" not in text.split("most", 1)[1], text
    seeded.add(Entry(content="word " * 1200, created_at=_day(10, 13)))
    seeded.commit()
    assert "1,212 words" in _ask(seeded, "summarise my month").text


def test_a_tap_on_a_column_and_escape_in_a_list_both_work_on_a_phone():
    """Blind test, 2026-12-22, at 390: a rule turned the columns off for touch, and below 600 every closed sheet of the
    app is a `.sheet-overlay`, so Escape was taken for theirs and a list on the page could not be left by it."""
    from pathlib import Path

    from tests._app_js import frontend_text

    css = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "utilities-lazy.css").read_text(encoding="utf-8")
    assert not re.search(r"\.stats-chart \.ask-chart-pt[^{]*\{[^}]*pointer-events: none", css)
    guard = re.search(r'event\.key !== "Escape" \|\| document\.querySelector\("([^"]+)"\)', frontend_text("statistics.js"))[1]
    assert ".sheet-overlay:not(.hidden)" in guard and not re.search(r"\.sheet-overlay(?!:not)", guard)
