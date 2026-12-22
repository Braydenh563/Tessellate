"""Asking after a number the person keeps ("what is dad's blood pressure"): `ai/kept_numbers_ask.py`.

The rule under test is as much about silence: a question whose words are not all a kept number's name and an asking
word is somebody else's question, and gets None.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta

import pytest

from tessellate.ai import kept_numbers, kept_numbers_ask

NOW = datetime(2026, 12, 21, 20, 0)
NOTES: list[dict] = []


def _write(days: int, text: str) -> None:
    NOTES.append({"id": len(NOTES) + 1, "content": text, "created_at": NOW - timedelta(days=days)})


for _days, _text in [(28, "Dad BP 148/92"), (20, "Dad BP 142/88, took it after lunch"), (9, "Dad BP 139/86"), (2, "Dad BP 136/84")]:
    _write(_days, _text)
for _days, _text in [(29, "Boiler pressure 1.2"), (18, "Boiler pressure 0.9 again"), (7, "Boiler pressure 0.8"), (0, "Boiler pressure 0.7")]:
    _write(_days, _text)
for _days, _text in [(27, "Ran 5k 33:10"), (17, "Ran 5k 32:20, wet"), (6, "Ran 5k 31:55")]:
    _write(_days, _text)
for _days, _text in [(5, "Slept 6 hours"), (3, "Slept 7.5 hours"), (1, "Slept 5 hours")]:
    _write(_days, _text)
for _days, _text in [(25, "Weight 82.4kg"), (11, "Weight 81.8kg"), (4, "Weight 81.2")]:
    _write(_days, _text)
for _days, _text in [(24, "Rent £900"), (12, "Rent £900"), (3, "Rent £950")]:
    _write(_days, _text)
SERIES = kept_numbers.read(NOTES)


def ask(question: str) -> kept_numbers_ask.Answer | None:
    return kept_numbers_ask.answer(SERIES, question, NOW)


def text(question: str) -> str:
    """The answer as it reads, its links as their words."""
    got = ask(question)
    assert got is not None, question
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", got.text)


@pytest.mark.parametrize("question", ["what is dad's blood pressure", "what's Dad's BP?", "dad's latest blood pressure", "what was dads bp last"])
def test_the_value_now_is_the_latest_reading_with_its_day_and_its_ends(question):
    got = ask(question)
    assert got.text.startswith("**Dad BP** was 136/84 on "), got.text
    assert "4 readings since" in got.text
    assert "[" in got.text and "(#/notes/4)" in got.text


def test_a_name_that_sits_inside_one_kept_number_is_that_number():
    assert text("what is the blood pressure").startswith("**Dad BP**")
    assert text("how is the pressure in the boiler").startswith("**Boiler pressure**")


def test_a_name_two_numbers_share_is_not_guessed():
    assert ask("what is the pressure") is None


@pytest.mark.parametrize("question", ["how has the boiler pressure changed", "is the boiler pressure going down", "boiler pressure over time", "how's the boiler pressure been"])
def test_a_change_is_said_from_the_first_to_the_latest_and_drawn(question):
    got = ask(question)
    assert "from 1.2 on" in text(question) and "to 0.7 today" in text(question)
    assert [r["value"] for r in got.chart["rows"]] == [1.2, 0.9, 0.8, 0.7]
    assert got.chart["by"] == "day"


@pytest.mark.parametrize("question", ["show my 5k times", "list my 5k times", "all my 5k times", "my 5k times", "what are my 5k times"])
def test_the_readings_are_listed_newest_first_as_they_were_written(question):
    got = ask(question)
    lines = [line for line in text(question).splitlines() if line.startswith("- ")]
    assert [line.split(": ")[-1] for line in lines] == ["31:55", "32:20", "33:10"], got.text
    assert len(got.rows) == 3


def test_a_chart_is_a_chart():
    got = ask("chart of dad's blood pressure")
    assert [(r["value"], r["value2"], r["text"]) for r in got.chart["rows"]][-1] == (136, 84, "136/84")
    assert ask("graph my weight").chart["title"] == "Weight"


@pytest.mark.parametrize(("question", "start"), [
    ("what's my fastest 5k", "Your fastest **5k** is 31:55, on "),
    ("what is my best 5k time", "Your fastest **5k** is 31:55, on "),
    ("slowest 5k", "Your slowest **5k** is 33:10, on "),
    ("what was dad's highest blood pressure", "The highest **Dad BP** is 148/92, on "),
    ("when was the boiler pressure lowest", "The lowest **Boiler pressure** is 0.7, today"),
])
def test_an_end_is_named_with_its_day(question, start):
    assert text(question).startswith(start), text(question)


@pytest.mark.parametrize(("question", "said"), [
    ("average sleep", "6.17 hours"),
    ("how much do I sleep on average", "6.17 hours"),
    ("what is dad's average blood pressure", "141/88"),
    ("average 5k time", "32:28"),
])
def test_an_average_is_the_plain_mean(question, said):
    assert said in text(question), text(question)


def test_how_i_sleep_and_weigh_are_the_numbers_kept():
    assert text("what have I been sleeping like").startswith("**Sleep** ")
    assert text("how much do I weigh").startswith("**Weight** was 81.2kg on ")


def test_a_time_named_keeps_only_its_readings():
    got = ask("what was dad's blood pressure in november")
    assert "148/92" in got.text and "136/84" not in got.text
    got = ask("average sleep this week")
    assert got is not None
    #: Nothing in the time named: said so, with the latest instead, never a wrong month's number as if it were right.
    got = ask("what was dad's blood pressure in march")
    assert got.text.startswith("No **Dad BP** is written down in March."), got.text
    assert "136/84" in got.text


@pytest.mark.parametrize(("question", "start"), [
    ("what was dad's lowest blood pressure this month", "The lowest **Dad BP** this month is 136/84, on Saturday 19 December, out of 3 readings."),
    ("what was dad's highest blood pressure in december", "The highest **Dad BP** in December is 142/88, on Tuesday 1 December, out of 3 readings."),
    ("average weight this month", "**Weight** this month averages 81.5kg over 2 readings: "),
    ("how has the boiler pressure changed this month", "**Boiler pressure** this month went from 0.9 on Thursday 3 December to 0.7 today. Those are the highest and lowest of 3 readings."),
    ("what was my weight in november", "**Weight** is written down once in November: 82.4kg, on Thursday 26 November."),
    ("lowest weight in november", "**Weight** is written down once in November: 82.4kg, on Thursday 26 November."),
    ("how did I sleep yesterday", "**Sleep** was 5 hours yesterday."),
])
def test_the_stretch_asked_about_is_named(question, start):
    assert text(question).startswith(start), text(question)


@pytest.mark.parametrize("question", [
    # What a thing is, not what it was.
    "what is blood pressure", "what's blood pressure?", "What is boiler pressure", "what is sleep", "what is a blood pressure", "what's BP",
    # What the notes say of it.
    "what did I write about weight", "what have I noted about my sleep", "what have I written about dad's blood pressure", "tell me about my weight", "what did I say about sleep",
    "what have I logged for weight", "anything about the boiler pressure", "show me notes about the boiler pressure",
    # A sum, and other people's questions.
    "how far did I run 5k", "who is Sam", "where is the boiler pressure", "what is the capital of France",
])
def test_what_a_thing_is_and_what_was_written_of_it_stay_with_the_notes(question):
    assert ask(question) is None


@pytest.mark.parametrize("question", ["what about dad's blood pressure", "what is dads blood pressure", "what is my weight", "what's the boiler pressure", "how is the boiler pressure", "what is blood pressure now"])
def test_whose_it_is_or_when_makes_it_the_number_kept(question):
    assert ask(question) is not None


@pytest.mark.parametrize("question", [
    "what is a normal blood pressure",
    "is dad's blood pressure too high",
    "why is the boiler pressure dropping",
    "what did the plumber say about the boiler pressure",
    "how do I raise the boiler pressure",
    "remind me to check the boiler pressure",
    "what is my goal weight",
    "write a poem about sleep",
    "boiler pressure",
    "sleep",
    "what is dad's phone number",
    "how much is the rent",
    "who ran the 5k",
    "note Dad BP 140/90",
    "",
])
def test_any_other_question_is_somebody_elses(question):
    assert ask(question) is None, ask(question)


def _over(*lines: str) -> list[kept_numbers.Series]:
    return kept_numbers.read([{"id": 900 + i, "content": text, "created_at": NOW - timedelta(days=9 - 2 * i)} for i, text in enumerate(lines)])


@pytest.mark.parametrize("question", [
    "how do I check the boiler pressure", "how to change the boiler pressure", "how do I read the boiler pressure", "how can I log my weight", "how should I measure the boiler pressure",
    "how do you take blood pressure", "how do I run a 5k",
])
def test_how_to_is_not_how_it_went(question):
    assert ask(question) is None, ask(question)


@pytest.mark.parametrize(("lines", "question"), [
    (("Read 30 pages", "Read 12 pages", "Read 41 pages"), "what did I read"),
    (("Read 30 pages", "Read 12 pages", "Read 41 pages"), "have you read"),
    (("Read 30 pages", "Read 12 pages", "Read 41 pages"), "what have I read"),
    (("Rent day 3", "Rent day 4", "Rent day 5"), "how much is the rent"),
    (("3 coffees", "2 coffees", "4 coffees"), "how many coffees did I have"),
])
def test_a_verb_or_a_total_is_another_question(lines, question):
    assert kept_numbers_ask.answer(_over(*lines), question, NOW) is None


def test_how_many_on_a_day_is_that_days():
    got = kept_numbers_ask.answer(_over("8,412 steps", "6,020 steps", "10,300 steps"), "how many steps did I do on 16 December", NOW)
    assert got is not None and "10,300" in got.text


@pytest.mark.parametrize("question", ["what's my blood pressure", "how has my blood pressure changed", "my latest blood pressure"])
def test_my_is_never_another_persons(question):
    assert ask(question) is None, ask(question)
    #: With both kept, "my" is the one with no name on it.
    mine = kept_numbers_ask.answer(_over("BP 120/80", "BP 121/79", "BP 118/77") + SERIES, question, NOW)
    assert mine is not None and mine.series.label == "BP"


def test_nothing_is_called_good_bad_or_normal():
    for question in ("what is dad's blood pressure", "how has dad's blood pressure changed", "average sleep", "my 5k times"):
        words = set(text(question).lower().replace(".", " ").split())
        assert not words & {"good", "bad", "normal", "high", "low", "healthy", "better", "worse", "improved", "great"}


def test_a_thousand_readings_are_not_a_thousand_sources():
    many = kept_numbers.read([{"id": i, "content": f"Weight {80 + i % 5}.{i % 9}kg", "created_at": NOW - timedelta(days=2000 - i)} for i in range(1, 1000)])
    got = kept_numbers_ask.answer(many, "how has my weight changed", NOW)
    ids = [r["note_id"] for r in got.rows]
    assert len(ids) <= kept_numbers_ask.SOURCES + 3 and ids[0] == 999 and 1 in ids
