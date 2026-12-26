"""The notes a turn is sent with a model up: the ones the question is about, not every note that holds a figure."""

from __future__ import annotations

from datetime import date

import pytest

from tessellate.ai import composer_digest, composer_long, composer_money
from tests.test_chat_general_1226 import _events

NOTES = [
    "Netflix is 10.99 a month, Spotify 11.99, gym 32",
    "Focaccia: 500 g strong flour, 7 g yeast, bake at 220 for 25 minutes",
    "Running: 5k in 29:40 today, new best",
    "Guitar: bar 12 still trips me up",
]


def _sent(ai_client, fake_ollama, question: str) -> str:
    for text in NOTES:
        ai_client.post("/entries", json={"content": text})
    fake_ollama.chat_calls.clear()
    fake_ollama.tool_rounds.clear()
    _events(ai_client, question)
    calls = fake_ollama.tool_rounds or fake_ollama.chat_calls
    return " ".join(str(m["content"]) for m in calls[-1])


@pytest.mark.parametrize(("asked", "holds", "leaves"), [
    ("how much do I spend on subscriptions a month?", "Netflix is 10.99", ("Focaccia", "Running: 5k", "Guitar")),
    ("plan my running for next week", "Running: 5k", ("Netflix", "Guitar")),
])
def test_the_note_the_question_is_about_is_sent(ai_client, fake_ollama, asked, holds, leaves):
    sent = _sent(ai_client, fake_ollama, asked)
    assert holds in sent
    assert not [name for name in leaves if name in sent]


def test_a_bare_price_with_its_period_is_a_rate_and_a_measure_is_no_spending():
    assert composer_money.records_amounts("Netflix is 10.99 a month", measured=False)
    assert not composer_money.records_amounts("Walked 8 km along the coast", measured=False)
    assert composer_money.records_amounts("Walked 8 km along the coast")


# ----------------------------------------------------------------- with no model

REGULAR = [
    {"id": 1, "content": NOTES[0]},
    {"id": 2, "content": "Physio: Hannah, Tuesdays 5:30pm, 45 pounds a time. Three sets of calf raises daily"},
    {"id": 3, "content": "Focaccia: 500 g strong flour, 400 g water, 10 g salt, fold four times, bake at 220 for 25 minutes"},
    {"id": 4, "content": "Felt flat all week. Slept badly, skipped the run, too much coffee after 3pm"},
    {"id": 5, "content": "Running: 5k in 27:40 on Sunday, left knee sore after"},
    {"id": 6, "content": "Car: MOT runs out on 14 March"},
]


@pytest.mark.parametrize(("asked", "says", "never"), [
    ("what do I pay for the physio", "£45 a time", "no amounts"),
    ("what do I pay for the gym", "gym 32 a month", "Netflix"),
    ("what do I pay for spotify", "Spotify 11.99 a month", "Netflix"),
    ("how much do I spend on subscriptions a month?", "54.98 a month in all", "no amounts"),
    ("what subscriptions do I pay for", "54.98 a month in all", "no amounts"),
    ("how hot do I bake the focaccia", "bake at 220", "do not say"),
    ("did I sleep well this week", "No, one note says: Slept badly", "nothing"),
    ("did I sleep badly", "Yes, one note says: Slept badly", "nothing"),
    ("did I go for a run", "Yes, one note says so: Running: 5k", "MOT"),
])
def test_a_plain_question_is_read_as_it_is_meant(asked, says, never):
    text = composer_digest.answer(asked, REGULAR, today=date(2026, 12, 26))["text"]
    assert says in text
    assert never not in text


@pytest.mark.parametrize(("asked", "parts"), [
    ("when is my physio and what do I pay", ["when is my physio", "what do I pay for my physio"]),
    ("who is my plumber and what does he charge", ["who is my plumber", "what does my plumber charge"]),
    ("where is the gym and when does it open", ["where is the gym", "when does the gym open"]),
    ("what goals do I have and how is it going with the garden", ["what goals do I have", "how is it going with the garden"]),
])
def test_the_second_half_keeps_what_the_first_is_about(asked, parts):
    assert composer_long.split_parts(asked) == parts


@pytest.mark.parametrize("question", ["whose birthday is next", "who has the next birthday", "who's next to host the book club"])
def test_whose_turn_comes_next_is_looked_for_among_the_persons_own(question):
    from tessellate.ai import general_ask

    assert general_ask.may_be_own(question)


@pytest.mark.parametrize("question", ["whose theory is relativity", "who wrote Hamlet", "who has won the most oscars"])
def test_a_who_question_on_the_world_is_not_taken_for_the_persons_own(question):
    from tessellate.ai import general_ask

    assert not general_ask.may_be_own(question)
