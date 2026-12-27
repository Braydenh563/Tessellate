"""Figures worked out from a note's own (L-chat-8402): a distance to a goal, a change in a series, a count times
a price, a list's sum, who owes whom, a scaled recipe, a stay's nights and a figure or day that changed.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import composer_worked
from tessellate.ai.composer_study import Ctx

NOW = datetime(2026, 12, 26, 12, 0)

_TEXTS = [
    "Weigh-ins\n2 Nov 91.0 kg. 20 Dec 88.5 kg. Goal 85 kg.",
    "Bike fund\nBike fund is at £310. Target £900 by May. Putting in £80 a month.",
    "Swim log\n3 Dec 1000m in 24:10. 10 Dec 1000m in 23:30. 19 Dec 1000m in 22:55.",
    "French mocks\nPass mark is 60 out of 100 to pass. Scored 52 on the last paper.",
    "Theatre night\nSeeing Hamlet with the group, 6 seats. £24 per ticket.",
    "Lisbon hotel\nHotel is £95 per night. Booked for 5 nights.",
    "Fence stain\nThe fence is about 30 square metres. One tin covers 10 square metres, want three coats.",
    "Outgoings\nSalary £3,100. Mortgage 900, water 40, broadband 35, insurance 25.",
    "IOUs\nPriti owes me £12 for lunch. I owe Sean £30 for petrol.",
    "Chickpea curry\nServes 2: 200g chickpeas, 1 onion, 100ml coconut milk, 2 tsp curry powder.",
    "Norway plan\nBergen 3 nights, Oslo 2 nights, Flam 1 night.",
    "Gym membership\nGym is £30 a month.",
    "Gym email\nThe gym goes up to £34 a month from 1 February 2027.",
    "Choir concert\nThe choir concert is on 4 March.",
    "Choir update\nThe choir concert has moved to 11 March.",
    "Pool notice\nThe pool opening has been moved to 3 May.",
]
NOTES = [{"id": i + 1, "content": text, "created_at": datetime(2026, 12, 1 + i % 20)} for i, text in enumerate(_TEXTS)]


def ask(question: str, *, history: list | None = None, notes: list | None = None) -> str:
    reply = composer_worked.answer(Ctx(question=question, notes=NOTES if notes is None else notes, now=NOW, history=history or []))
    return reply.text if reply else ""


def has(question: str, *parts: str, **kw) -> None:  # noqa: ANN003
    said = ask(question, **kw)
    assert all(p in said for p in parts), f"{question!r} -> {said!r}"


@pytest.mark.parametrize("question", [
    "how far am I from my goal weight",
    "how much more do I have to lose to hit my target weight",
    "how much weight left to go",
    "how close am I to my weight goal",
    "how far off my weight target am i",
    "how many kg until I reach my goal weight",
])
def test_weight_to_go(question):
    has(question, "3.5 kg", "85 kg", "Weigh-ins")


@pytest.mark.parametrize("question", [
    "how much more do I need for the bike fund",
    "how much is left to save for the bike",
    "how far off is the bike fund",
    "how much short is my bike fund",
    "how much more money do I need for the bike",
    "how close am I to the bike target",
])
def test_fund_to_go(question):
    has(question, "£590", "£900", "£310")


@pytest.mark.parametrize("question", [
    "will I hit the bike fund target by May?",
    "will I reach my bike target by May",
    "am I going to make the bike fund by May",
    "can I hit the bike goal by May",
    "am I on track for the bike fund",
    "will I get there for the bike by May",
])
def test_fund_by_month(question):
    has(question, "No", "£710", "£190", "£118")


@pytest.mark.parametrize("question", [
    "how much faster is my 1000m swim",
    "how much has my swim time improved",
    "how much quicker am I swimming",
    "have I got faster at swimming",
    "how much time have I taken off my swim",
    "what's the change in my swim times",
])
def test_series_change(question):
    has(question, "1 min 15 s", "24:10", "22:55")


@pytest.mark.parametrize("question", [
    "did I swim better than last time",
    "was my last swim quicker than the one before",
    "did I do better than last time at swimming",
])
def test_last_time(question):
    has(question, "35 s", "23:30", "22:55")


@pytest.mark.parametrize("question", [
    "how many more marks do I need than last time",
    "how many marks more than my last paper do I need",
    "how much higher do I need to score to pass",
    "how many more marks to pass French",
    "how far off passing am I in French",
    "how many extra marks do I need to pass",
])
def test_marks(question):
    has(question, "8", "60", "52")


@pytest.mark.parametrize("question,total", [
    ("how much are the theatre tickets altogether", "£144"),
    ("what's the total for Hamlet", "£144"),
    ("how much will the theatre night cost in all", "£144"),
    ("how much would theatre tickets be for 3 of us", "£72"),
    ("how much is the Lisbon hotel going to cost in total", "£475"),
    ("cost of the hotel for two nights", "£190"),
])
def test_count_times_price(question, total):
    has(question, total)


@pytest.mark.parametrize("question", [
    "how much per head for the theatre if one person doesn't pay",
    "theatre: what's it each if Sean drops out",
    "split the theatre cost between 5",
])
def test_per_head(question):
    has(question, "£28.80")


def test_per_head_follows_the_ask_before():
    has("and per head if Priti can't pay?", "£28.80", history=[{"question": "how much are the theatre tickets altogether", "answer": "£144"}])


@pytest.mark.parametrize("question", [
    "how much stain do I need",
    "how many tins of stain for the fence",
    "how much fence stain should I buy",
])
def test_coverage(question):
    has(question, "9 tins", "30", "10")


@pytest.mark.parametrize("question", [
    "what are my total monthly bills",
    "add up my outgoings",
    "how much are my bills altogether",
    "what do my outgoings come to",
    "total of my monthly bills from the outgoings note",
    "what's the sum of my bills",
])
def test_bills(question):
    has(question, "£1,000" if "£" in ask(question) else "1,000", "Mortgage")
    assert "Salary" not in ask(question)


@pytest.mark.parametrize("question,parts", [
    ("who owes me money", ("Priti", "£12")),
    ("does anyone owe me anything", ("Priti", "£12")),
    ("who do I owe", ("Sean", "£30")),
    ("do I owe anybody money", ("Sean", "£30")),
    ("who owes who money", ("Priti", "Sean")),
    ("what do I still owe people", ("Sean", "£30")),
    ("how much does Priti owe me", ("£12",)),
])
def test_debts(question, parts):
    has(question, *parts)


@pytest.mark.parametrize("question,parts", [
    ("half the chickpea curry", ("100 g chickpeas", "50 ml coconut milk", "1 tsp curry powder")),
    ("halve the curry recipe", ("100 g chickpeas",)),
    ("double the chickpea curry", ("400 g chickpeas", "4 tsp curry powder")),
    ("chickpea curry for 6", ("600 g chickpeas", "3 onion")),
    ("scale the curry recipe to 4 people", ("400 g chickpeas",)),
    ("can you do the chickpea curry for 4 instead of 2", ("400 g chickpeas",)),
])
def test_recipe(question, parts):
    has(question, *parts)


def test_recipe_follows_the_ask_before():
    has("for 4 instead of 2", "400 g chickpeas", history=[{"question": "what is in the chickpea curry", "answer": "200g chickpeas"}])


@pytest.mark.parametrize("question", [
    "how many nights in Norway altogether",
    "how long am I in Norway in total",
    "how many nights is the Norway trip in all",
    "total nights in Norway",
    "how many nights altogether for Norway",
    "how long is the Norway trip altogether",
])
def test_nights(question):
    has(question, "6 nights")


@pytest.mark.parametrize("question,parts", [
    ("how much is the gym", ("£30", "£34", "1 February 2027")),
    ("what is my gym fee", ("£30", "£34")),
    ("how much will the gym be in March", ("£34",)),
    ("what will I be paying for the gym in April", ("£34",)),
    ("how much is the gym in January", ("£30",)),
    ("what's the gym going to cost in February", ("£34",)),
])
def test_changed_figure(question, parts):
    has(question, *parts)


@pytest.mark.parametrize("question,day", [
    ("when is the choir concert now", "11 March"),
    ("when's the choir concert", "11 March"),
    ("what day is the choir concert now", "11 March"),
    ("what date is the choir concert", "11 March"),
    ("when does the pool open", "3 May"),
    ("when will the pool be opening now", "3 May"),
])
def test_moved(question, day):
    has(question, day)


@pytest.mark.parametrize("question", [
    "how far am I from my reading goal",
    "how much more do I need for the car fund",
    "will I hit my running target by June",
    "how much faster is my marathon",
    "how much are the cinema tickets altogether",
    "how much paint do I need for the shed",
    "what are my total monthly bills for 2019",
    "half the lasagne recipe",
    "how many nights in Peru altogether",
    "how much is the parking",
    "when is the dentist now",
    "how far is it to the moon",
    "how much do I owe the taxman in general",
    "who owns the gym",
    "when did the choir form",
    "how many weeks until 25 May",
    "how much faster am I this month than last month",
    "is it better to pay off my card or put the money in the bike fund",
    "when did I last go swimming and how far",
    "am I heavier or lighter at swimming than last time",
    "how much better is the Lisbon hotel",
])
def test_not_caught(question):
    assert ask(question) == "", question


def test_an_archived_note_is_not_read():
    notes = [{**NOTES[8], "archived": True}]
    assert ask("who owes me money", notes=notes) == "No note says anyone owes you money."  # said since L-chat-8402; what is archived is not told


def test_the_turn_reaches_it(client):
    for text in _TEXTS:
        client.post("/entries", json={"content": text})
    for question, part in (("who owes me money", "Priti"), ("half the chickpea curry", "100 g chickpeas"), ("how much faster is my 1000m swim", "1 min 15 s")):
        answer = "".join(e.get("delta", "") for e in _events(client, question) if e["type"] == "answer")
        assert part in answer, (question, answer)


def _events(client, question):
    import json

    with client.stream("POST", "/chat/stream", json={"question": question, "history": []}) as reply:
        return [json.loads(line) for line in reply.iter_lines() if line.strip()]


@pytest.mark.parametrize("question", [
    "we go in spring, can you remind me roughly what the Hamlet tickets cost for two of us",
    "could you remind me how much the theatre costs for 2",
])
def test_a_recall_is_no_reminder(question):
    from tessellate.ai import commands

    assert commands.read_typed(question, NOW) is None
    has(question, "£48")


def test_a_reminder_to_check_stays_one():
    from tessellate.ai import commands

    assert commands.read_typed("can you remind me to check what tickets cost on friday", NOW)["intent"] == "reminder"
