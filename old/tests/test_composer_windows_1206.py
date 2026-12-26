"""Source text: one check reads the question box's follow-on placeholder, set in the page's script; the rest drive the composer through the routes.

Date windows in the composer, from the owner's notebook (2026-12-06).

L-chat-315: "what did I write during the week of november 11" was answered
"I looked, and during the week is not in anything you wrote on November 11":
the reader took "november 11" as one day and left "during the week" as a
subject. Every window phrase (week of D, the week before or after D, the
weekend of D, the fortnight of D, the month of M, between D and E, since D)
resolves to its span, and no leftover word of it is ever a subject.

Fixed clock: Sunday 6 December 2026, 10:00. The notebook: a gym note on
Tuesday 10 November, a diagram document made Wednesday 11 November, a lecture
note on Friday 13 November, a golf note on 3 November (the week before) and a
note on 20 November (the week after).
"""

from __future__ import annotations

import re
from datetime import date, datetime

import pytest

from tessellate.ai import composer_intent, when
from tessellate.core import clock
from tessellate.core.database import Document
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

NOW = datetime(2026, 12, 6, 10, 0)
TODAY = NOW.date()
WEEK_OF = "what did I write during the week of november 11"


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: TODAY)


def _note(session, content: str, made: str, updated: str | None = None):
    entry = manager.create_entry(session, content)
    entry.created_at = datetime.fromisoformat(made)
    entry.updated_at = datetime.fromisoformat(updated or made)
    #: An edit after the day it was written moves `edited_at` (manager.mark_edited), never only updated_at.
    entry.edited_at = datetime.fromisoformat(updated) if updated else None
    session.commit()
    manager.record_dates(session, entry, now=entry.created_at)
    session.commit()
    return entry


@pytest.fixture
def notebook(session):
    _note(session, "Golf\n\nPlayed nine holes with Dad.", "2026-11-03T10:00")
    _note(session, "Gym\n\nPush day: bench press, dips and a short run.", "2026-11-10T08:00")
    _note(session, "Cloud lecture\n\nThree lectures on containers and orchestration for CAB432.", "2026-11-13T15:00")
    _note(session, "Groceries\n\nMilk, eggs and rice for the week.", "2026-11-20T09:00")
    session.add(Document(title="Diagram 2026-11-11 07:10 l0xb", content="graph TD\n  A[Start] --> B", created_at=datetime(2026, 11, 11, 7, 10)))
    session.commit()


def d(month: int, day: int) -> date:
    return date(2026, month, day)


#: (phrase, first day, last day); 11 November 2026 is a Wednesday.
AROUND = [
    ("the week of november 11", d(11, 9), d(11, 15)),
    ("during the week of november 11", d(11, 9), d(11, 15)),
    ("in the week of 11 november", d(11, 9), d(11, 15)),
    ("the week of the 11th of november", d(11, 9), d(11, 15)),
    ("the week before november 11", d(11, 4), d(11, 10)),
    ("the week after november 11", d(11, 12), d(11, 18)),
    ("the week following november 11", d(11, 12), d(11, 18)),
    ("the week leading up to november 11", d(11, 4), d(11, 10)),
    ("the weekend of november 14", d(11, 14), d(11, 15)),
    ("the weekend of november 11", d(11, 14), d(11, 15)),
    ("the weekend before november 11", d(11, 7), d(11, 8)),
    ("the weekend after november 11", d(11, 14), d(11, 15)),
    ("the fortnight of november 11", d(11, 9), d(11, 22)),
    ("the fortnight before november 11", d(10, 28), d(11, 10)),
    ("the month of november", d(11, 1), d(11, 30)),
    ("during the month of october", d(10, 1), d(10, 31)),
    ("the month before november 11", d(10, 11), d(11, 10)),
]


@pytest.mark.parametrize(("phrase", "first", "last"), AROUND, ids=[a[0] for a in AROUND])
def test_a_unit_around_a_day_is_its_span(phrase, first, last):
    got = when.span(phrase, TODAY, "past")
    assert got is not None and got[:2] == (first, last), (phrase, got)


@pytest.mark.parametrize(("phrase", "first", "last"), AROUND, ids=[a[0] for a in AROUND])
def test_the_whole_phrase_is_found_inside_a_question(phrase, first, last):
    question = f"what did I write {phrase}?"
    found = when.find(question)
    assert [question[a:b].lower() for a, b, _ in found] == [phrase], found


@pytest.mark.parametrize(("phrase", "first", "last"), AROUND, ids=[a[0] for a in AROUND])
def test_a_window_phrase_leaves_no_subject(phrase, first, last):
    plan = composer_intent.plan(f"what did I write {phrase}", TODAY)
    assert plan.kind == "recall" and plan.terms == [] and plan.window == (first, last), plan


@pytest.mark.parametrize("phrase", ["the week of the term", "the month of ramadan", "the week of my exams", "week of"])
def test_a_unit_of_a_thing_is_not_a_window(phrase):
    assert when.span(phrase, TODAY, "past") is None


@pytest.mark.parametrize("question", [
    "what did I write during the week of november 2 about the gym",
    "what did I do the weekend of november 28",
    "what did I write during that period last week",
])
def test_the_no_match_line_never_quotes_a_window_word(client, notebook, question):
    said = _ask(client, question, history=[])["text"].lower()
    for leftover in (r"about (?:during|the week|that period)", r"about about", r"(?:during the|the) week(?:end)? is not", r"period is not", r"“(?:during|the)"):
        assert not re.search(leftover, said), (question, said)


def test_the_week_of_a_day_answers_with_the_whole_week(client, notebook):
    said = _ask(client, WEEK_OF, history=[])["text"]
    assert "about during" not in said.lower() and "is not in anything" not in said, said
    assert "Gym" in said and "Cloud lecture" in said and "Diagram" in said, said
    assert "Golf" not in said and "Groceries" not in said, said


# L-chat-310: a typed follow-on after a date answer reads "that week" as the
# asked week, and a window counts the notes changed in it, not only those made.

FIRST_DAY = "what did I write on november 11"


@pytest.fixture
def daily(session):
    """Three notes written this past week and a diary made in October that the
    owner writes in every day (changed on 5 December)."""
    _note(session, "Run\n\nFive kilometres before work.", "2026-12-01T07:00")
    _note(session, "Groceries\n\nRice, eggs, coffee.", "2026-12-03T18:00")
    _note(session, "Lecture\n\nWeek 13 revision lecture for CAB432.", "2026-12-04T11:00")
    _note(session, "Diary\n\nToday I studied for the exam.", "2026-10-01T21:00", updated="2026-12-05T21:00")


@pytest.mark.parametrize("asked", [
    "what else did I do that week", "what notes did I make or update that week?", "what else did I write that week",
    "and what did I change that week", "anything else that week?",
])
def test_that_week_after_a_day_is_the_days_week(asked):
    from tessellate.ai import composer_shift

    got = composer_shift.follow(asked, FIRST_DAY, {}, TODAY)
    assert got is not None and "9 November" in got and "15 November" in got, (asked, got)


def test_that_day_after_a_week_is_not_read_as_a_week():
    from tessellate.ai import composer_shift

    got = composer_shift.follow("what else did I do that day", FIRST_DAY, {}, TODAY)
    assert got is not None and "11 November" in got and "15 November" not in got, got


@pytest.mark.parametrize("asked", ["what did I change in the last 7 days", "what notes did I edit last week", "what did I update this week"])
def test_a_changed_verb_asks_for_the_window(asked):
    plan = composer_intent.plan(asked, TODAY)
    assert plan.kind == "recall" and plan.terms == [], plan


def test_the_last_seven_days_hold_the_notes_written_and_changed(client, daily):
    said = _ask(client, "What did I write in the last 7 days?", history=[])["text"]
    for title in ("Run", "Groceries", "Lecture", "Diary"):
        assert title in said, (title, said)
    #: The diary was written in October: it is listed as changed, never counted as written this week.
    assert re.match(r"You wrote three notes", said) and "Written earlier and changed in the last 7 days:" in said, said
    assert re.search(r"\[Diary\]\(#/notes/\d+\) \(first written Thu 1 Oct\)", said), said


def test_a_typed_follow_up_reads_that_week(client, notebook, session):
    _note(session, "Reading list\n\nThree papers on agents.", "2026-10-20T09:00", updated="2026-11-12T20:00")
    first = _ask(client, FIRST_DAY, history=[])["text"]
    second = _ask(client, "what notes did I make or update that week", history=[{"question": FIRST_DAY, "answer": first}])["text"]
    for title in ("Gym", "Cloud lecture", "Diagram", "Reading list"):
        assert title in second, (title, second)
    assert "Golf" not in second and "Groceries" not in second, second


def test_a_model_is_handed_the_changed_notes_too(ai_client, fake_ollama, daily):
    """Decision 75: the window the composer reads is the model's."""
    _ask(ai_client, "What did I write in the last 7 days?", use_tools=False, history=[])
    rounds = [*fake_ollama.chat_calls[-1:], *fake_ollama.tool_rounds[-1:]]
    sent = "\n".join(str(m.get("content") or "") for messages in rounds for m in messages)
    assert "Today I studied for the exam." in sent and "Five kilometres" in sent, sent[-900:]


def test_a_day_answer_offers_its_week_made_or_changed(client, notebook, session):
    _note(session, "Standup\n\nTalked through the cloud assignment.", "2026-11-11T09:00")
    events = _ask(client, FIRST_DAY, history=[])
    asks = [a for e in events.get("offer", []) for a in (e.get("offer") or {}).get("asks") or []]
    asks += [s for e in events.get("suggestions", []) for s in e.get("questions") or e.get("suggestions") or []]
    asks += [str(n) for e in events.get("grounding", []) for n in e.get("next") or []]
    assert "What did I make or change that week?" in str(events.get("offer")) + str(asks), (events.get("text"), asks)


def test_the_question_box_asks_for_a_follow_up_after_an_answer():
    from tests._app_js import app_js_text

    js = app_js_text()
    assert 'box.placeholder = "Ask a follow-up"' in js and "box.dataset.idlePlaceholder" in js


@pytest.mark.parametrize(
    ("typed", "said"),
    [
        ("/yesterday", "what did I write yesterday"),
        ("/made last week", "what did I write last week"),
        ("/thisweek", "what did I write this week"),
        ("/backup", "/backup"),
        ("what did I write today", "what did I write today"),
    ],
)
def test_a_day_command_is_read_as_the_sentence_it_stands_for(typed, said):
    from tessellate.ai import composer_shift

    assert composer_shift.asked_plainly(typed) == said


def test_the_day_before_a_week_is_one_day_at_its_edge():
    from tessellate.ai import composer_shift

    got = composer_shift._shifted("the day before that", "what did I write from 9 November 2026 to 15 November 2026", TODAY)
    assert got and " to " not in got and "8" in got, got
