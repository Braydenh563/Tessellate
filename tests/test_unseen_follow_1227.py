"""Misses of a second set of asks nobody building the composer had seen (L-chat-8402), by class: a follow-on
read against the answer before it, who owes whom, a present given, and a fact card that opens on its fact."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tessellate.ai import general_ask, question_noise, run_records

RUNS = "# Running\n20 Dec 5k in 31:12. 26 Dec 5k parkrun 30:05. Goal: under 28 min by Easter."
SOUP = "# Mum's lentil soup\n200g red lentils, 1 onion, 2 carrots, 1 tsp cumin, 900ml veg stock. Simmer 25 min, squeeze of lemon at the end."
GIFTS = "# Christmas presents given\nDad: gardening gloves and a bird feeder. Nia: lego botanical set. Mum: the blue scarf."
LENT = "Lent Tom £60 on 11 Dec for the gig tickets, he said he'd pay back after payday."
NIA = "Nia's birthday is 9 February, she'll be 7. Wants a swimming party."
DENTIST = "# Dentist\nDr Anand, Tuesday 12 January at 9:40. Need to ask about the chipped molar."
WORK = "# Work: Harlow project\nDeadline for the revised floor plans is 15 January. Client contact is Priyanka Desai."


def _turn(client, question, history):
    with client.stream("POST", "/chat/stream", json={"question": question, "history": history[-4:]}) as got:
        events = [json.loads(line) for line in got.iter_lines() if line.strip()]
    turn = {"question": question, "answer": "".join(e.get("delta", "") for e in events if e["type"] == "answer")}
    for event in events:
        if event["type"] == "frame":
            turn["frame"] = event["frame"]
    return turn


def _talk(client, notes, *asks):
    for note in notes:
        client.post("/entries", json={"content": note})
    history: list[dict] = []
    for ask in asks:
        history.append(_turn(client, ask, history))
    return history[-1]["answer"]


def test_a_question_run_together_is_still_what_a_follow_on_leans_on(client):
    assert "15 January" in _talk(client, [WORK], "whens the harlow deadline", "how long is that from now")
    assert "to on 15" not in _talk(client, [], "whens the harlow deadline", "how long is that from now")


def test_what_day_is_that_is_the_weekday_of_the_date_told(client):
    said = _talk(client, [DENTIST], "when am i at the dentist", "what day is that")
    assert "Tuesday 12 January" in said and "chipped" not in said


@pytest.mark.parametrize("ask", ["double it", "double it for 4 more people", "and can you double that"])
def test_double_it_doubles_the_recipe_told(client, ask):
    said = _talk(client, [SOUP], "how do i make mums soup", ask)
    assert "400 g red lentils" in said and "say anything about" not in said


def test_a_present_given_is_told_and_the_next_person_asked_of(client):
    assert _talk(client, [GIFTS], "what did i get dad for xmas").startswith("You got Dad gardening gloves and a bird feeder.")
    assert "lego botanical set" in _talk(client, [], "what did i get dad for xmas", "what about for nia")
    assert "blue scarf" in _talk(client, [], "what did i get dad for xmas", "and mum?")


def test_and_mum_after_another_follow_on_is_the_same_question(client):
    assert "blue scarf" in _talk(client, [GIFTS], "what did i get dad for xmas", "what about for nia", "and mum?")


PLUMBER = "Plumber for the dripping tap: Rhys, 07700 900482. He can do weekdays after 4."


@pytest.mark.parametrize(("ask", "greeting", "says"), [
    ("text rhys asking if he can come wed about the tap", "Hi Rhys,", "whether you can come"),
    ("reply to mum saying ill ring her tonight after spanish", "Hi Mum,", "I'll ring you tonight after Spanish."),
    ("write a text to tom asking for the 60 quid back", "Hi Tom,", "60 quid back"),
    ("write a thank you message to mrs oyelaran for looking after the cat", "Dear Mrs Oyelaran,", "looking after the cat"),
])
def test_a_message_to_a_person_is_written_whatever_notes_name_them(client, ask, greeting, says):
    said = _talk(client, [PLUMBER, NIA], ask)
    assert said.startswith(greeting) and says in said and "[name]" not in said


@pytest.mark.parametrize("ask", ["text rhys asking if he can come wed about the tap", "write a text to rhys asking if he can come on wednesday"])
def test_a_message_goes_to_a_name_no_note_has(client, ask):
    """In the app "rhys" was read as "rays" unless a note named him."""
    said = _talk(client, [NIA], ask)
    assert "Hi Rhys," in said and "ays" not in said.replace("days", "")


def test_a_slip_in_a_message_is_still_put_right(client):
    said = _talk(client, [NIA], "write a mesage to my neigbour asking about the fence")
    assert "neighbour" in said.lower() and "neigbour" not in said


def test_a_groan_before_a_feeling_is_answered_as_the_feeling():
    assert question_noise.social_kind("ugh im so tired") == "emotion" and question_noise.social_kind("ugh") == "frustrated"


def test_money_lent_is_money_owed(client):
    assert "Tom owes you £60 for the gig tickets" in _talk(client, [LENT], "who owes me money")
    assert _talk(client, [], "do i owe anyone").startswith("No note says you owe anyone")


@pytest.mark.parametrize("ask", ["when is dads birthday", "when is dad's birthday", "when is mum's birthday"])
def test_a_birthday_no_note_gives_is_not_another_persons(client, ask):
    said = _talk(client, [NIA, SOUP], ask)
    assert "9 February" not in said and "what you mean" not in said and "did not catch" not in said


def test_two_runs_on_one_line_are_two_runs(client):
    assert "30:05" in _talk(client, [RUNS], "whats my best 5k")
    assert run_records._SPLIT.split("5k in 31:12. 26 Dec 5k in 30:05")[1].startswith("26 Dec")


def test_a_fact_asked_both_ways_opens_on_the_fact():
    """"Is chocolate bad for cats" was answered "No. Chocolate is toxic": a card asked as "can" and as "is it bad"
    may not open on yes or no."""
    cards = json.loads((Path(general_ask.__file__).parent / "data" / "general_facts.json").read_text(encoding="utf-8"))["cards"]
    both = [c for c in cards if re.search(r"\b(?:bad|poison\w*|toxic|harmful|dangerous|unsafe)\b", " ".join(c["ask"])) and re.search(r"^(?:can|is it (?:safe|ok))\b", "\n".join(c["ask"]), re.M)]
    assert both and not [c["ask"][0] for c in both if re.match(r"\W*(?:yes|no)\b", c["answer"], re.I)]


@pytest.mark.parametrize(("ask", "says"), [("who owes me money", "No note says anyone owes you money."), ("do i owe anyone money", "No note says you owe anyone money.")])
def test_no_debt_written_is_said_not_advice_on_lending(client, ask, says):
    said = _talk(client, [NIA], ask)
    assert said.startswith(says) and "From your" not in said


PAID_BACK = "# Money lent\nLent Jonno £60 on 2 December for the gig tickets. He paid £20 back on 15 Dec."


def test_a_debt_paid_in_part_is_what_is_left(client):
    said = _talk(client, [PAID_BACK], "how much does jonno still owe me")
    assert "£40" in said and "£60" not in said


def test_a_debt_paid_back_whole_is_no_debt(client):
    assert "No note says anyone owes you money" in _talk(client, [PAID_BACK.replace("£20", "£60")], "who owes me money")


def test_every_subscription_of_a_list_is_in_its_sum(client):
    said = _talk(client, ["# Subscriptions\nNetflix £12.99, Spotify £11.99, gym £34 a month (haven't been since September), cloud storage £2.49."], "what do i pay every month for subscriptions altogether")
    assert "£61.47" in said and "cloud storage" in said


def test_a_day_something_was_done_on_is_behind(client):
    garden = "# Garden\nPlant garlic done 10 Nov. Cut back the raspberries in February."
    assert "in about" not in _talk(client, [garden], "when did i plant the garlic")


def test_a_question_after_a_groan_is_answered_not_thanked(client):
    said = _talk(client, ["# Work\nOn leave until 4 January. First day back: chase Marcus about the Q1 budget sheet."], "back to work soon ugh. what have i got to do first day")
    assert "Marcus" in said and "Thanks for telling me" not in said


def test_a_trip_in_the_ask_is_added_from_the_ask(client):
    """A quiz note's "£2 each" answered it."""
    quiz = "# Quiz night\nThursdays 8pm at the Railway, £2 each. We came second."
    said = _talk(client, [quiz], "if the flights are 130 each for 2 of us plus 4 nights at 90 a night whats that")
    assert "620" in said and "Quiz" not in said


def test_a_note_to_a_neighbour_is_written(client):
    said = _talk(client, ["# Spare keys\nSpare front door key is with Mrs Adeyemi at number 14."], "note to mrs adeyemi asking if she can let the plumber in on wednesday")
    assert "Dear Mrs Adeyemi" in said and "let the plumber in" in said and "Subject" not in said


def test_a_job_not_done_is_chased_politely(client):
    said = _talk(client, [NIA], "reword this so its more polite: you still havent fixed the fence and its doing my head in")
    assert "the fence hasn't been fixed yet" in said and "Could you let me know" in said and "head in" not in said


@pytest.mark.parametrize("ask", ["how many nights in Norway altogether", "how many nights altogether for Norway"])
def test_the_nights_of_a_trip_named_only_in_its_title(client, ask):
    """`composer_span` counts a named place; asked through the app, since the worked reader leaves the place to it."""
    assert "6 nights" in _talk(client, ["Norway plan\nBergen 3 nights, Oslo 2 nights, Flam 1 night."], ask)


def test_a_card_is_looked_up_by_what_was_said_not_by_going_through_them_all(monkeypatch):
    """A long ask is read part by part; at every card's keys for every part it took three seconds."""
    from tessellate.ai import composer_known

    calls, met = [], composer_known._met
    monkeypatch.setattr(composer_known, "_met", lambda key, word: calls.append(key) or met(key, word))
    words = frozenset("my friend is coming over tonight and i remember some lentil thing written down somewhere how long does it take".split())
    composer_known._by_keys("advice", words)
    assert len(calls) < 200, len(calls)


def test_a_question_asked_again_compiles_no_table_of_patterns(client):
    """Python keeps 512 inline patterns for the whole app; past that each question compiled 400 again, 40 ms of every answer."""
    import re

    asks = ["who's doing the payments bug", "what's the guest wifi called", "how much is my rent", "how many nights is japan altogether"]
    for ask in asks * 2:
        _talk(client, ["The payments bug is with Priya."], ask)
    made, real = [], re._compiler.compile
    re._compiler.compile = lambda pattern, flags=0: made.append(pattern) or real(pattern, flags)
    try:
        for ask in asks:
            _talk(client, [], ask)
    finally:
        re._compiler.compile = real
    assert len(made) < 40 * len(asks), len(made)
