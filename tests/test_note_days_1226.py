"""A day a note tells from the day it was written is answered with its date (L-chat-8402): one place, `ai/day_pinned`,
reads every shape, so a new way of saying a day needs no line of its own."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from tessellate.ai import composer_day_said, day_pinned, realise
from tessellate.core.database import Entry
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

WRITTEN = date(2026, 12, 16)  # a Wednesday

#: What was written, and how it is said nine days on, and in the next year.
SHAPES = [
    ("Ringing mum on Thursday about the party", "Ringing mum on Thursday 17 December about the party", "17 December 2026"),
    ("Ringing mum thursday", "Ringing mum on Thursday 17 December", "17 December 2026"),
    ("Dinner Friday night", "Dinner on the night of Friday 18 December", "18 December 2026"),
    ("Dentist next Tuesday at 3pm", "Dentist on Tuesday 22 December at 3pm", "22 December 2026 at 3pm"),
    ("Out of office until Monday", "Out of office until Monday 21 December", "21 December 2026"),
    ("Boiler man coming tomorrow morning", "on the morning of Thursday 17 December", "on the morning of 17 December 2026"),
    ("Quiz tonight at 8", "on Wednesday 16 December at 8", "on 16 December 2026 at 8"),
    ("Saw Tom last night", "on the night of Tuesday 15 December", "on the night of 15 December 2026"),
    ("Handing in the essay in two weeks", "Handing in the essay on 30 December", "30 December 2026"),
    ("Party a fortnight today", "Party on 30 December", "30 December 2026"),
    ("Exam a week on Friday", "Exam on 25 December", "25 December 2026"),
    ("Holiday in 3 months", "Holiday in March 2027", "Holiday in March"),
    ("Results in a couple of weeks", "Results around 30 December", "around 30 December 2026"),
    ("It ends at the end of the month", "It ends on 31 December", "on 31 December 2026"),
    ("Due by tomorrow", "Due by 17 December", "Due by 17 December 2026"),
    ("The day after tomorrow is the gym test", "18 December is the gym test", "18 December 2026"),
    ("Drinks later this week", "Drinks later in the week of 14 December", "14 December 2026"),
    ("Moved house last year", "Moved house in 2025", "in 2025"),
    ("Wedding next year", "Wedding in 2027", "in 2027"),
]
#: Said the same on any day: a date in full, a name, a rule, a title.
STANDS = ["Party on 14 March", "Keep the Tuesday run slow", "Note what tomorrow needs before bed", "Reading Tomorrow and Tomorrow and Tomorrow",
          "The last week of term is quiet", "Bins go out every Friday", "It took two weeks to dry"]


def _pin(text: str, today: date) -> str:
    told = composer_day_said._TODAY.set(today)  # noqa: SLF001
    try:
        return composer_day_said._pin(text, WRITTEN)  # noqa: SLF001
    finally:
        composer_day_said._TODAY.reset(told)  # noqa: SLF001


@pytest.mark.parametrize(("text", "soon", "later"), SHAPES, ids=[s[0] for s in SHAPES])
def test_the_day_a_note_tells_is_said_as_its_date(text, soon, later):
    assert soon in _pin(text, WRITTEN + timedelta(days=9))
    assert later in _pin(text, date(2027, 2, 1))


@pytest.mark.parametrize("text", STANDS)
def test_what_tells_no_day_of_its_own_is_left_alone(text):
    assert _pin(text, date(2027, 2, 1)) == text
    assert realise.pin_deictic(text, WRITTEN, date(2027, 2, 1)) == text


@pytest.mark.parametrize("text", ["Boiler man coming tomorrow morning", "Handing in the essay in two weeks", "Drinks tonight"])
def test_a_note_of_today_keeps_its_words(text):
    assert realise.pin_deictic(text, WRITTEN, WRITTEN) == text


def test_a_second_person_line_takes_the_same_reading():
    assert realise.pin_deictic("You hand in the essay in a fortnight", WRITTEN, date(2027, 2, 1)) == "You hand in the essay on 30 December 2026"


def test_says_when():
    assert day_pinned.says_when("Rent goes up next month", WRITTEN) and day_pinned.says_when("Out in 3 days", WRITTEN)
    assert not day_pinned.says_when("Lena joins on day two", WRITTEN)


NOTES = [
    ("Call\nRinging mum on Thursday about the party.", 3, "when am I ringing mum", "Thursday 24 December"),
    ("Dentist next Tuesday at 3pm.", 10, "when is my dentist appointment", "Tuesday 22 December at 3pm"),
    ("Started the new job last Monday.", 40, "when did I start the new job", "Monday 9 November"),
    ("Handing in the essay in two weeks.", 5, "when do I hand in the essay", "4 January 2027"),
    ("Picnic with Sam on Saturday.", 400, "when was the picnic with Sam", "Saturday 22 November 2025"),
    ("Rent goes up next month to £900.", 35, "when does the rent go up", "in December"),
]


def test_when_is_answered_with_the_date(client, session, monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 12, 26, 12))
    for text, ago, *_ in NOTES:
        note = session.get(Entry, client.post("/entries", json={"content": text}).json()["id"])
        note.created_at = note.updated_at = note.created_at - timedelta(days=ago)
        session.commit()
    said = {question: _ask(client, question)["text"] for _, _, question, _ in NOTES}
    assert not {q: said[q] for *_, q, want in NOTES if want not in said[q]}
    #: One date in each: the day it was written is not put beside the day it tells.
    assert "(16 December)" not in said["when is my dentist appointment"] and "(16 November)" not in said["when did I start the new job"]


#: The notebook's own answer comes before the general one, and a whole list before its best three.
def test_what_they_keep_comes_before_general_knowledge(client, session):
    for text in ("Gift ideas\nMum: a good apron. Lena: the ceramics class.", "Marathon plan\nLong run on Sunday."):
        client.post("/entries", json={"content": text, "tags": [f"tag{i}{text[0].lower()}" for i in range(5)]})
    assert "apron" in _ask(client, "gift for mum?")["text"]
    assert "ceramics" in _ask(client, "what should I get Lena for a gift")["text"]
    assert "General knowledge" not in _ask(client, "how many invoices do I have")["text"]
    assert "Keyboard shortcuts" in _ask(client, "what keyboard shortcuts are there")["text"]
    tags = _ask(client, "what tags do I use")["text"]
    assert all(f"tag{i}{c}" in tags for i in range(5) for c in "gm")


@pytest.mark.parametrize("text", ["3 October: 5 km in 28 minutes", "Swam 1 km in 25 mins", "Finished the paper in two hours"])
def test_how_long_a_thing_took_is_no_day(text):
    from datetime import date

    from tessellate.ai import day_pinned

    assert day_pinned.pinned(text, date(2026, 10, 3), date(2026, 10, 17))[0] == text


def test_a_year_away_names_the_month():
    from datetime import date

    from tessellate.ai import day_pinned

    assert day_pinned.pinned("next one due in a year", date(2026, 11, 10), date(2026, 12, 20))[0] == "next one due in November 2027"


@pytest.mark.parametrize("text", ["I go to gym at 9pm on Tuesday for legs", "I swim at 7 on Friday with Ade", "We meet noon Thursday at the cafe"])
def test_an_hour_before_a_weekday_leaves_it_the_weekday_it_is(text):
    """The habit's weekday is `_pin_weekdays`' to read, and stays one."""
    assert realise.pinned(text, WRITTEN, date(2027, 2, 1)) == (text, False)


@pytest.mark.parametrize(("text", "said"), [
    ("Plumber coming Wednesday the 23rd, 8am", "Wednesday 23 December"),
    ("Meet on Friday the 18th at noon", "on Friday 18 December"),
    ("Quiz on Friday, 18 Dec", "Friday, 18 Dec"),
])
def test_a_weekday_and_its_day_are_said_once(text, said):
    got = _pin(text, date(2026, 12, 17))
    assert said in got and got.count("Dec") == 1, got
