"""Which sentences are a guess about how something will turn out (`ai/promises_guess.py`), and when it comes due.

Two tables written before the reader: what it must read, with the day it is asked about, and what looks like it
and is not. The second matters more: being asked to mark something you never guessed is worse than not being asked."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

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

#: The shapes people put a guess in, beyond a cue word: a stance of any kind, then a claim about what is to come. With
#: no day in it, it is asked a season on.
SHAPES = [
    ("No way the extension is done for Easter.", None),
    ("There's not a cat in hell's chance they finish the bypass.", None),
    ("70% chance we get the flat on Marlow Road.", None),
    ("60/40 that we move to Bristol before the year's out.", date(2026, 12, 31)),
    ("Can't see the bake sale clearing more than £150 this year.", None),
    ("My money's on Priya handing in her notice before Easter.", None),
    ("I wouldn't be surprised if Tom quits by June.", date(2026, 6, 1)),
    ("I'd be amazed if the client signs.", None),
    ("Something tells me the landlord raises the rent.", None),
    ("The roof won't last the winter, mark my words.", None),
    ("Planning permission will get refused first go, I'm resigned to it.", None),
    ("They'll accept the board seat point, I can feel it.", None),
    ("Honestly reckon my phone contract goes up again.", None),
    ("The plumber won't show.", None),
    ("The hydrangea isn't coming back.", None),
    ("We're never going to finish the kitchen.", None),
    ("Our lot are going to get relegated.", None),
    ("I'm 90% sure Gran will refuse to use the tablet.", None),
    ("Pretty sure I've failed the statistics paper.", None),
    ("My gut says it's a boy.", None),
    ("I expect to be asked to redo the whole thing.", None),
    ("I don't think he's got another summer in him.", None),
    ("cant see my knee being right for the ski trip if im honest.", None),
    ("Not a doubt in my head the vote passes.", None),
]

#: The same words, and nothing of the writer's own to mark.
NEAR = [
    "I think I will make soup on Sunday.",
    "I doubt that he ever read the letter.",
    "The bread should be ready in 40 minutes.",
    "I'm expecting a parcel on Friday.",
    "I think we need more chairs by Saturday.",
    "I expect Dan forgot again.",
    "I guess that makes sense.",
    "The guarantee will run out in May.",
    "The library will be closed on Monday.",
    "School will finish at noon on Friday.",
    "Book review: the ending will surprise nobody.",
    "The film will be out in March.",
    "I'd say the blue one.",
    "Payment will be taken on the 3rd.",
    "Sure, Friday works.",
    "My flight will land at 6 on Thursday.",
    "I think everyone enjoyed Saturday.",
    "I'm fairly sure I locked the door this morning.",
    "He will be 40 in June.",
    "I think the budget needs another look before we go to the board.",
    "I'm never drinking cider again.",
    "This queue is going to outlive me.",
    "Night shift is going to kill me.",
    "Can't think about anything else tonight.",
    "I bet that felt good.",
    "I was so sure the shop closed at six.",
    "Shops like that will argue over anything.",
    "I will never forget the look on her face.",
    "I'm not sure whether it will rain.",
    "Not sure where this scene goes next.",
    "Thinking I might learn Welsh this year.",
    "We expect all staff to be in the office on Tuesdays from 6 April.",
    "Weather app: 80% chance of rain Saturday.",
    "The bus company says fares will go up in June.",
    "Mum keeps saying Theo will be a drummer.",
    "My horoscope says money is coming my way this week.",
    "Water it every evening. Otherwise it'll sulk.",
    "Tomatoes will split if you water them unevenly.",
    "Chances of passing go up if you actually practise, said the teacher.",
    "In my comic the robot mayor announces that by Friday all cats will pay tax.",
    "Reckon up the receipts before the end of the month.",
    "Sunday: roast, then call Uncle Pat.",
    "Bet you anything I've misread the dress code again.",
    "Rent is going up £100 from June.",
    "The kids want to know if it'll snow for Easter.",
    "I'm afraid of the dark stairwell at work.",
]

#: Eighty notes by two writers who had not seen the reader, half of them guesses. Read once each as a blind test
#: (15 of 19 then 13 of 19 found, 3 then 1 of 21 false) and mended since, so they hold the line and prove no more.
SEEN = Path(__file__).parent / "fixtures" / "guess_notes.jsonl"


def _guess(text: str) -> date | None:
    found = [line for line in promises_read.read_note(text, WRITTEN) if line.kind == "guesses"]
    return found[0].due if found else None


@pytest.mark.parametrize(("text", "due"), GUESSES)
def test_a_guess_is_read_with_the_day_it_is_asked_about(text, due):
    assert _guess(text) == due


@pytest.mark.parametrize("text", NOT_GUESSES)
def test_what_is_no_guess_is_left_alone(text):
    assert _guess(text) is None


@pytest.mark.parametrize(("text", "due"), SHAPES)
def test_a_guess_is_read_by_its_shape(text, due):
    read = _guess(text)
    assert read is not None
    assert due is None or read == due
    assert read > WRITTEN.date()


@pytest.mark.parametrize("text", NEAR)
def test_what_shares_the_words_of_a_guess_is_left_alone(text):
    assert _guess(text) is None


def test_a_guess_with_no_day_is_asked_a_season_on():
    assert _guess("The plumber won't show.") == WRITTEN.date() + promises_guess.UNDATED


def test_notes_by_people_who_never_saw_the_reader():
    notes = [json.loads(line) for line in SEEN.read_text(encoding="utf-8").splitlines()]
    found = [one["note"] for one in notes if one["guess"] and _guess(one["note"])]
    false = [one["note"] for one in notes if not one["guess"] and _guess(one["note"])]
    assert false == []
    assert len(found) >= 58 and sum(one["guess"] for one in notes) == 68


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


def _seen(client, *ids: str) -> None:
    sent = client.post("/promises/guesses/asked", json={"ids": list(ids)})
    assert sent.status_code == 204


def _ids(client) -> list[str]:
    return [one["id"] for one in client.get("/promises").json()["guesses"]["due"]]


@pytest.mark.parametrize("said", ["I bet the fence takes 2 weeks.", "I reckon the merger falls through."])
def test_one_that_was_seen_and_left_is_not_asked_again(client, write, monkeypatch, said):
    write(20 if "2 weeks" in said else 95, said)
    write(21, "I bet the roof takes 2 weeks.")
    one = next(o for o in client.get("/promises").json()["guesses"]["due"] if o["quote"] == said)
    _seen(client, one["id"])
    assert said in _due(client), "it stands for the day it was asked"
    pin_clock(monkeypatch, SUITE_NOW + timedelta(days=1))
    assert _due(client) == ["I bet the roof takes 2 weeks."]
    _seen(client, one["id"])
    assert _due(client) == ["I bet the roof takes 2 weeks."], "a page left open does not bring it back"
    #: The page that asked can still answer.
    sent = client.post(f"/promises/guesses/{one['id']}", json={"state": "right"})
    assert sent.status_code == 200


def test_being_seen_is_not_an_answer_and_never_replaces_one(client, session, write):
    for n in range(5):
        write(20 + n, f"I bet job {n} takes 2 weeks.")
    ids = _ids(client)
    client.post(f"/promises/guesses/{ids[0]}", json={"state": "wrong"})
    _seen(client, *ids)
    assert client.get("/promises").json()["guesses"]["score"] is None
    assert sorted(state for state, _ in promise_rows.marks(session).values()) == ["asked"] * 4 + ["wrong"]


def test_what_is_not_due_or_not_there_is_not_marked_as_asked(client, session, write):
    note = write(1, "I bet the fence takes 2 weeks.")
    _seen(client, f"{note}-{promises.key_of('I bet the fence takes 2 weeks')}", "9-nothing")
    assert promise_rows.marks(session) == {}


def test_one_that_was_seen_is_let_go_with_its_archived_note(client, session, write):
    note = write(20, "I bet the fence takes 2 weeks.")
    _seen(client, *_ids(client))
    session.get(Entry, note).archived_at = SUITE_NOW
    session.commit()
    assert _due(client) == []


def test_that_it_was_asked_is_carried_in_an_export(client, session, write):
    note = write(20, "I bet the fence takes 2 weeks.")
    _seen(client, *_ids(client))
    carried = promise_rows.carried(session)[note]
    promise_rows.unmark(session, note, carried[0]["key"])
    promise_rows.take_in(session, note, carried)
    assert promise_rows.marks(session)[note, carried[0]["key"]][0] == "asked"


def test_a_guess_cannot_be_marked_before_its_day(client, write):
    note = write(1, "I bet the fence takes 2 weeks.")
    key = promises_read.read_note("I bet the fence takes 2 weeks.", SUITE_NOW)[0].quote.rstrip(".")
    sent = client.post(f"/promises/guesses/{note}-{promises.key_of(key)}", json={"state": "right"})
    assert sent.status_code == 409


def test_a_promise_with_nobody_named_and_a_bare_them_is_read():
    """"Them" was read back to a name the sentence never gives, and the note's whole reading stopped there."""
    found = promises_read.read_note("Planted the tomatoes. I said I would water them.", WRITTEN)
    assert [line.what for line in found] == ["planted"], found
