"""Which sentences are a guess about how something will turn out (`ai/promises_guess.py`), and when it comes due.

Two tables written before the reader: what it must read, with the day it is asked about, and what looks like it
and is not. The second matters more: being asked to mark something you never guessed is worse than not being asked."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from tessellate.ai import promises, promises_guess, promises_read
from tessellate.core.database import Entry
from tessellate.repo import promises as promise_rows
from tests._clock import SUITE_NOW, pin_clock

#: A Wednesday.
WRITTEN = datetime(2026, 3, 4, 10, 0)

GUESSES = [
    ("I reckon this takes 5 weeks.", date(2026, 4, 8)),
    ("We will probably finish by March.", date(2027, 3, 1)),
    ("I bet it rains Saturday.", date(2026, 3, 7)),
    ("I think the build will pass on Friday.", date(2026, 3, 6)),
    ("I guess the parcel will arrive tomorrow.", date(2026, 3, 5)),
    ("I suspect the roof will leak again this month.", date(2026, 3, 31)),
    ("I expect the report will be done next week.", date(2026, 3, 15)),
    ("I doubt the council will reply this month.", date(2026, 3, 31)),
    ("I'd say the move will cost more than planned by June.", date(2026, 6, 1)),
    ("My guess is the kitchen will be ready by 20 April.", date(2026, 4, 20)),
    ("My bet: Marcus will have the job by Friday.", date(2026, 3, 6)),
    ("I predict house prices will fall next year.", date(2027, 12, 31)),
    ("Prediction: we'll have 200 users by the end of the month.", date(2026, 3, 31)),
    ("I'll bet the train is going to be late tomorrow.", date(2026, 3, 5)),
    ("I bet Sam wins the match on Saturday.", date(2026, 3, 7)),
    ("It will probably snow this weekend.", date(2026, 3, 8)),
    ("The migration will probably take 3 days.", date(2026, 3, 7)),
    ("This should take about a fortnight.", date(2026, 3, 18)),
    ("The thesis should be finished by June.", date(2026, 6, 1)),
    ("Odds are the flight gets cancelled tomorrow.", date(2026, 3, 5)),
    ("Chances are it'll be sold out by Friday.", date(2026, 3, 6)),
    ("I give it two weeks before the tap drips again.", date(2026, 3, 18)),
    ("I reckon the garden will need another four weekends, so done by 1 May.", date(2026, 5, 1)),
    ("I'm betting the offer comes through next month.", date(2026, 4, 30)),
    ("I reckon we'll probably get the keys in May.", date(2026, 5, 31)),
    ("We are likely to run out of budget by September.", date(2026, 9, 1)),
    ("I think it's going to be a two week job.", date(2026, 3, 18)),
    ("I estimate the rewrite will take 6 months.", date(2026, 9, 4)),
    ("I think we will finish the survey this week.", date(2026, 3, 8)),
    ("She will probably be back by Monday.", date(2026, 3, 9)),
    ("I bet the queue won't be long on Sunday.", date(2026, 3, 8)),
    ("- I reckon the paint dries by tonight.", date(2026, 3, 4)),
    ("I guess this will take about an hour.", date(2026, 3, 4)),
    ("My estimate is 3 weeks.", date(2026, 3, 25)),
    ("My guess is about a fortnight.", date(2026, 3, 18)),
    ("I'm guessing the bill comes to more next month.", date(2026, 4, 30)),
    ("I'm reckoning the paint dries by Friday.", date(2026, 3, 6)),
    ("Reckon it'll be a month.", date(2026, 4, 4)),
    ("Reckon it rains Saturday.", date(2026, 3, 7)),
    ("Bet the train is late tomorrow, it'll be chaos.", date(2026, 3, 5)),
    ("5 quid says it snows on Saturday.", date(2026, 3, 7)),
    ("A tenner says we lose on Sunday.", date(2026, 3, 8)),
    ("£5 says Marcus gets the job by Friday.", date(2026, 3, 6)),
    ("I'm probably going to finish by Friday.", date(2026, 3, 6)),
    ("It will probably take 2 weeks to hear back after Friday.", date(2026, 3, 20)),
    ("I reckon it'll take 2 weeks, starting in June.", date(2026, 6, 15)),
]

NOT_GUESSES = [
    "Will it rain on Saturday?",
    "Do you think we will finish by March?",
    "I wonder whether it will rain tomorrow.",
    "Sam thinks we will finish by March.",
    "Tom reckons this takes 5 weeks.",
    "The forecast says it will probably rain Saturday.",
    "Lena said she'll probably be late on Friday.",
    "Priya's guess is that it will take a month.",
    "According to the builder it will probably take 6 weeks.",
    '"I bet it rains Saturday," said Dan.',
    "> I reckon this takes 5 weeks.",
    "He wrote: “we will probably finish by March”.",
    "I hope we finish by March.",
    "I wish it would rain this week.",
    "Hopefully the parcel will arrive tomorrow.",
    "I'd love it if we were done by June.",
    "We will finish by March.",
    "The meeting will be on Friday.",
    "I'll call Mum on Sunday.",
    "I'll probably have pizza tonight.",
    "We'll probably go to the coast this weekend.",
    "I think I'll stay in tomorrow.",
    "I reckon I'll buy the blue one next week.",
    "I think we should finish by March.",
    "The course takes 5 weeks.",
    "It rained on Saturday.",
    "I bet that was fun last week.",
    "I thought it would rain on Saturday.",
    "I guessed it would take a week.",
    "I think Marcus is lovely.",
    "I reckon the old car was better.",
    "I bet you're tired after this week.",
    "If it rains Saturday we will probably stay in.",
    "Maybe it will rain tomorrow.",
    "You should probably take the train on Friday.",
    "I bet £20 on the horse on Saturday.",
    "Guess who is coming on Friday.",
    "I expect you to be there on Monday.",
    "Recipe: it should take 20 minutes to brown.",
    "I reckon she'll like it.",
    "We're probably going to order takeaway tonight.",
    "I'm most likely going to stay in this weekend.",
    "Probably going to order takeaway tonight.",
    "Probably gonna paint the shed on Saturday.",
    "I'm guessing we'll order takeaway tonight.",
    "I bet you can't do it by Friday.",
    "Bet you couldn't finish it in a week.",
    "I bet you won't eat that before Saturday.",
    "5 quid says it snows.",
    "My estimate is attached, due Friday.",
    "The bet slip says Saturday.",
    "I'm thinking of ordering takeaway tonight.",
    "Guess what is happening on Friday.",
]


def _guess(text: str) -> date | None:
    found = [line for line in promises_read.read_note(text, WRITTEN) if line.kind == "guesses"]
    return found[0].due if found else None


@pytest.mark.parametrize(("text", "due"), GUESSES)
def test_a_guess_is_read_with_the_day_it_is_asked_about(text, due):
    assert _guess(text) == due


@pytest.mark.parametrize("text", NOT_GUESSES)
def test_what_is_no_guess_is_left_alone(text):
    assert _guess(text) is None


def test_the_table_is_half_things_that_are_not_guesses():
    assert len(GUESSES) + len(NOT_GUESSES) >= 60 and len(NOT_GUESSES) * 2 >= len(GUESSES) + len(NOT_GUESSES)


def test_a_promise_is_not_also_a_guess():
    lines = promises_read.read_note("I told Lena I'd probably send the photos by Friday.", WRITTEN)
    assert [line.kind for line in lines].count("guesses") == 0


def test_two_guesses_on_one_line_are_each_read():
    lines = promises_read.read_note("I bet it rains Saturday. I reckon the job takes 2 weeks.", WRITTEN)
    assert [line.due for line in lines if line.kind == "guesses"] == [date(2026, 3, 7), date(2026, 3, 18)]


def test_the_quote_is_the_sentence_as_written():
    (line,) = promises_read.read_note("**I bet** it rains Saturday.", WRITTEN)
    assert (line.quote, line.who, line.side) == ("I bet it rains Saturday.", "", "")


def test_a_note_with_no_cue_is_not_split_into_sentences(monkeypatch):
    monkeypatch.setattr(promises_guess, "read", lambda *a: pytest.fail("a plain note was read"))
    assert promises_read.read_note("Oats and apples.", WRITTEN) == []


# -- asked once, marked, counted --------------------------------------------


@pytest.fixture()
def write(session, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)

    def add(days_ago: float, content: str, **fields) -> int:
        entry = Entry(content=content, created_at=SUITE_NOW - timedelta(days=days_ago), **fields)
        session.add(entry)
        session.commit()
        return entry.id

    return add


def _due(client) -> list[str]:
    return [one["quote"] for one in client.get("/promises").json()["guesses"]["due"]]


def test_a_guess_is_asked_after_its_day_and_never_before(client, write):
    write(10, "I bet the job takes 2 weeks.")
    write(20, "I bet the fence takes 2 weeks.")
    write(100, "I bet the roof takes 2 weeks.")
    assert _due(client) == ["I bet the fence takes 2 weeks."]


@pytest.mark.parametrize("state", ["right", "wrong", "partly", "dropped"])
def test_an_answer_is_the_last_time_it_is_asked_and_can_be_taken_back(client, write, state):
    write(20, "I bet the fence takes 2 weeks.")
    (one,) = client.get("/promises").json()["guesses"]["due"]
    sent = client.post(f"/promises/guesses/{one['id']}", json={"state": state})
    assert sent.status_code == 200
    assert _due(client) == []
    client.post(f"/promises/guesses/{one['id']}", json={"state": "clear"})
    assert _due(client) == ["I bet the fence takes 2 weeks."]


def test_nothing_is_said_of_how_good_they_are_until_five_are_marked(client, write):
    for n, thing in enumerate(["fence", "roof", "gate", "shed", "path", "wall"]):
        write(20 + n, f"I bet the {thing} takes 2 weeks.")
    due = client.get("/promises").json()["guesses"]["due"]
    for one, state in zip(due, ["right", "right", "wrong", "partly", "dropped"], strict=False):
        score = client.post(f"/promises/guesses/{one['id']}", json={"state": state}).json()["score"]
    assert score is None
    score = client.post(f"/promises/guesses/{due[5]['id']}", json={"state": "right"}).json()["score"]
    assert score == {"right": 3, "wrong": 1, "partly": 1}


def test_nothing_of_a_private_note_is_asked_or_counted(client, session, write):
    note = write(20, "I bet the fence takes 2 weeks.")
    (one,) = client.get("/promises").json()["guesses"]["due"]
    session.get(Entry, note).is_private = True
    session.commit()
    body = client.get("/promises").json()
    assert "fence" not in str(body)
    sent = client.post(f"/promises/guesses/{one['id']}", json={"state": "right"})
    assert sent.status_code == 404


def test_a_guess_is_in_no_column_and_no_count_of_promises(client, write):
    write(20, "I bet the fence takes 2 weeks.")
    body = client.get("/promises").json()
    assert (body["mine"], body["theirs"], sum(body["counts"].values())) == ([], [], 0)


def test_an_outcome_is_carried_in_an_export(client, session, write):
    note = write(20, "I bet the fence takes 2 weeks.")
    (one,) = client.get("/promises").json()["guesses"]["due"]
    client.post(f"/promises/guesses/{one['id']}", json={"state": "partly"})
    carried = promise_rows.carried(session)[note]
    promise_rows.unmark(session, note, carried[0]["key"])
    promise_rows.take_in(session, note, carried)
    assert promise_rows.marks(session)[note, carried[0]["key"]][0] == "partly"


def test_a_guess_written_twice_keeps_its_answer_when_one_note_goes(client, session, write):
    first = write(20, "I bet the fence takes 2 weeks.")
    write(20, "I bet the fence takes 2 weeks!")
    (one,) = client.get("/promises").json()["guesses"]["due"]
    sent = client.post(f"/promises/guesses/{one['id']}", json={"state": "right"})
    assert sent.status_code == 200
    gone = client.delete(f"/entries/{first}")
    assert gone.status_code < 300
    assert _due(client) == []


def test_the_same_words_due_on_another_day_are_asked_again(client, write):
    write(200, "I bet the fence takes 2 weeks.")
    write(20, "I bet the fence takes 2 weeks.")
    assert _due(client) == ["I bet the fence takes 2 weeks."]


def test_a_guess_cannot_be_marked_before_its_day(client, write):
    note = write(1, "I bet the fence takes 2 weeks.")
    key = promises_read.read_note("I bet the fence takes 2 weeks.", SUITE_NOW)[0].quote.rstrip(".")
    sent = client.post(f"/promises/guesses/{note}-{promises.key_of(key)}", json={"state": "right"})
    assert sent.status_code == 409


def test_a_promise_with_nobody_named_and_a_bare_them_is_read():
    """"Them" was read back to a name the sentence never gives, and the note's whole reading stopped there."""
    found = promises_read.read_note("Planted the tomatoes. I said I would water them.", WRITTEN)
    assert [line.what for line in found] == ["planted"], found
