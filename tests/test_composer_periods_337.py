"""L-chat-337 (composer audit 1206, #21): a comparison of two named notes
compares them; a period summary groups its notes by theme; "what should I
read next" names the next unread title; every ask the composer offers has
a fixture here. Fixed clock: Thursday 29 October 2026, 10:00 (the book)."""

from __future__ import annotations

import datetime as dt
import re

import pytest

from tests.test_composer_grammar_1029b import book  # noqa: F401  (the fixture)

D = dt.datetime
MODES = pytest.mark.parametrize("chat", [False, True], ids=["ask", "chat"])

NOTES = [
    ("# Garden plan\n\nPlant tomatoes and basil in the raised bed. Water the garden daily.", D(2026, 10, 3, 9)),
    ("# Garden pests\n\nSlugs in the garden again, beer traps for the tomatoes.", D(2026, 10, 9, 9)),
    ("# Running log\n\nRan 5k in the park, legs tired. Running shoes worn.", D(2026, 10, 12, 9)),
    ("# Running goals\n\nRun a half marathon in spring; running three times a week.", D(2026, 10, 20, 9)),
]


@MODES
def test_two_named_notes_with_nothing_shared_are_compared_not_counted(book, chat):  # noqa: F811
    lead = book(NOTES)("compare garden plan and running log", chat).strip().split("\n")[0]
    assert "Garden plan" in lead and "Running log" in lead, lead
    assert "no subject in common" in lead and "3 October" in lead and "12 October" in lead, lead
    assert "mention" not in lead, lead


@MODES
def test_two_named_notes_say_what_they_share(book, chat):  # noqa: F811
    lead = book(NOTES)("compare garden plan with garden pests", chat).strip().split("\n")[0]
    assert "both speak of" in lead and "tomatoes" in lead, lead
    #: Word count is no verdict on two notes (L-chat-487): the lead says what they share and which is older; "which is longer" is its own question.
    assert "older" in lead and "longer" not in lead, lead


@MODES
@pytest.mark.parametrize("question", ["summarise this month", "sum up my october", "what did I do this month", "recap october"])
def test_a_month_is_summed_up_by_theme_not_by_day(book, question, chat):  # noqa: F811
    said = book(NOTES)(question, chat)
    assert "**Garden** (two notes)" in said and "**Running** (" in said and "**Atlas** (four notes)" in said, said
    assert not re.search(r"^- \*\*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d", said, re.M), said


@MODES
def test_a_week_stays_a_log_by_day(book, chat):  # noqa: F811
    said = book(NOTES)("what did I do last week", chat)
    assert re.search(r"^- \*\*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d", said, re.M) and "notes):" not in said, said


@MODES
@pytest.mark.parametrize("question", ["what should I read next", "what book should I read next", "what's next on my reading list", "what to read next"])
def test_read_next_names_the_list_title_not_already_under_way(book, question, chat):  # noqa: F811
    said = book(NOTES)(question, chat)
    first = said.strip().split("\n")[0]
    assert "Thinking, Fast and Slow" in first and "Reading list" in first, said
    assert "The Overstory" not in first, said


@MODES
def test_read_next_skips_a_ticked_title(book, chat):  # noqa: F811
    ask = book([*NOTES, ("# Books to read\n\n- [x] Piranesi\n- [ ] Klara and the Sun", D(2026, 10, 29, 8))])
    first = ask("what should I read next", chat).strip().split("\n")[0]
    assert "Klara and the Sun" in first and "Piranesi" not in first, first


# --- every ask the composer offers as a chip answers over a notebook (audit #21: "busiest month" failed) ---

def _offered() -> list[str]:
    import inspect

    from tessellate.ai import composer_suggest, composer_talk

    chips = re.findall(r'"([A-Z][^"{}]*\?)"', inspect.getsource(composer_talk.acts_for) + inspect.getsource(composer_talk._plain_acts) + inspect.getsource(composer_talk._empty_day_acts))
    #: "that week" reads the day answered before it: tests/test_composer_windows_1206.py asks it after one.
    chips = [c for c in chips if "that week" not in c]
    return list(dict.fromkeys([*composer_suggest._TRY, *composer_suggest._ASK_FOR.values(), *chips,
                               *("Notebook statistics", "List my categories"), *map(composer_talk._chart_chip, ("time", "weekday"))]))


_FAILED = re.compile(r"I could not tell|I cannot run that|put it another way|not sure what you|I did not find|no notes? (?:match|about)", re.I)


def test_the_offered_asks_are_the_ones_read_from_source():
    asks = _offered()
    assert "Which was my busiest month?" in asks and "Take a tag off" in asks and len(asks) >= 25, asks


@pytest.mark.parametrize("question", _offered())
def test_every_offered_ask_answers(book, question):  # noqa: F811
    said = book(NOTES)(question, True)
    assert said.strip() and not _FAILED.search(said), said
