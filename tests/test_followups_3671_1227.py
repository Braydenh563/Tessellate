"""Follow-ons and short asks read from the note the last answer led with, no model (L-chat-3671): the price, the
length, the days, who and what for of one line; the lines of an answer weighed, added and ordered; runs counted."""

from __future__ import annotations

import json
from datetime import timedelta

import pytest

from tessellate.ai import composer_dialogue, composer_line_figures, realise, run_records
from tessellate.core import clock
from tessellate.core.database import Entry

NOTES = [
    (40, "Subscriptions\nSpotify 11.99 a month\nNetflix 16.99 a month\niCloud 4.50 a month"),
    (30, "Tom's birthday: 14 March"),
    (25, "Dentist is Dr. Patel on High Street. The receptionist is Anita"),
    (20, "Mum's birthday is 3 February. She wants a bird feeder and a new scarf"),
    (15, "STAT1070 final is 22 January at 9am in the Great Hall"),
    (14, "Signed up for swimming lessons, 8 weeks, $120, starts 12 January at the Leisure Centre"),
    (12, "Flying to Lisbon with Priya on 9 January at 7:40am from Gatwick. Back 16 January."),
    (9, "Lent £40 to Sam for the concert tickets"),
    (8, "ACC2100: need to study chapters 4 to 7 and the cash flow statement for the exam"),
    (7, "Spanish class at the community centre on Wednesdays at 6pm, $15 a class, with Dana"),
    (3, "Joined two clubs: chess and rowing"),
    (2, "Spent 90 on golf clubs"),
]
RUNS = [(9, "Ran 5 km in 29 min"), (1, "Ran 8 km in 43 min, felt strong")]


def _ask(client, question: str, history: list[dict]) -> dict:
    """One turn as the app sends it, with what the app keeps of the answer for the next: its frame and its lines."""
    got = client.post("/chat/stream", json={"question": question, "history": history})
    assert got.status_code == 200
    turn = {"question": question, "answer": ""}
    for line in got.text.splitlines():
        event = json.loads(line) if line.strip() else {}
        turn["answer"] += event.get("delta") or "" if event.get("type") == "answer" else ""
        turn |= {key: event[key] for key in ("frame", "objects") if event.get(key)}
    return turn


@pytest.fixture
def notebook(client, session):
    def filled(notes):
        for ago, text in notes:
            made = client.post("/entries", json={"content": text})
            assert made.status_code == 201, (text, made.text)
            session.get(Entry, made.json()["id"]).created_at = clock.wall() - timedelta(days=ago)
            session.commit()

        def talk(*asks: str) -> list[str]:
            history: list[dict] = []
            for ask in asks:
                history.append(_ask(client, ask, history))
            return [turn["answer"] for turn in history]
        return talk
    return filled


@pytest.mark.parametrize("opens, follows", [
    ("tell me about the swimming lessons", {
        "how much will it cost": "$120", "for how long": "8 weeks", "what days": "12 January", "where is it": "The Leisure Centre", "how much is it": "$120",
        "who with": "It does not say with who"}),
    ("what money did I lend", {"to who": "To Sam", "how much": "£40", "what for": "For the concert tickets"}),
    ("when am I flying", {"who with": "With Priya", "how long for": "7 nights, from 9 January", "where from": "From Gatwick"}),
    ("tell me about the spanish class", {"what days": "On Wednesdays", "how much": "$15", "who with": "With Dana", "for how long": "It does not say for how long"}),
])
def test_a_follow_on_is_read_from_the_note_just_shown(notebook, opens, follows):
    said = notebook(NOTES)(opens, *follows)
    for want, got in zip(follows.values(), said[1:], strict=True):
        assert got.startswith(want), said


@pytest.mark.parametrize("ask, want", [
    ("cheapest subscription", "iCloud, 4.50"),
    ("what is my cheapest subscription", "iCloud, 4.50"),
    ("most expensive subscription", "Netflix, 16.99"),
    ("how many subscriptions do I have", "Three: Spotify, Netflix and iCloud"),
    ("who am I going with", "With Priya"),
    ("what do I need to study for accounting", "For ACC2100, need to study chapters 4 to 7"),
])
def test_a_short_ask_leads_with_the_thing_asked_for(notebook, ask, want):
    assert notebook(NOTES)(ask)[0].startswith(want)


@pytest.mark.parametrize("ask, want", [
    ("when do I fly", "9 January"), ("what does mum want for her birthday", "bird feeder"), ("when is the stat1070 final", "22 January"),
    ("when is tom's birthday", "14 March"), ("who is my dentist's receptionist", "Anita"), ("how much did I lend tom", "nothing lent to Tom")])
def test_a_short_ask_finds_its_line(notebook, ask, want):
    said = notebook(NOTES)(ask)[0]
    assert want in said and "£40" not in said, said


@pytest.mark.parametrize("ask", ["how many runs", "how many runs did I do", "how many times did I run"])
def test_runs_are_counted_whatever_words_the_notes_use(notebook, ask):
    said = notebook(RUNS)(ask)[0]
    assert said.startswith("You ran twice, on ") and "(5 km)" in said and "(8 km)" in said and "disagree" not in said, said


def test_the_faster_run_is_the_one_with_the_better_pace(notebook):
    assert "8 km in 43 min (5:22 a km)" in notebook(RUNS)("which was my faster run")[0]


def test_the_lines_of_an_answer_are_added_weighed_and_ordered(notebook):
    said = notebook(RUNS)("list my runs", "total them", "how many of them are over 6", "sort them by date", "which was fastest", "actually never mind")
    assert "13 km" in said[1] and "1:12:00" in said[1], said
    assert "One of those 2 is over 6 km" in said[2], said
    assert "5:22 a km" in said[4], said
    assert not any(w in said[5] for w in ("run", "km", "note")), said


def test_a_list_of_prices_is_added_and_weighed(notebook):
    said = notebook(NOTES)("list my subscriptions", "total them", "how many of them are over 10", "which is cheapest")
    assert "33.48" in said[1] and "Spotify" in said[2] and "Netflix" in said[2] and "iCloud" not in said[2], said
    assert said[3].startswith("Spotify 11.99 a month. That is the cheapest of the 2"), said


def test_on_clubs_narrows_to_the_clubs(notebook):
    assert "chess and rowing" in notebook(NOTES)("how much did I spend this month", "on clubs?")[1]


@pytest.mark.parametrize("line, held", [
    ("Spotify 11.99 a month", [(11.99, "")]), ("Blue Haven $640", [(640, "$")]), ("21 December, 5 km, 29:00", [(5, "km"), (1740, "time")]),
    ("Meet at 7:40 on 9 January", [])])
def test_a_line_holds_its_figures_and_no_day_or_clock(line, held):
    assert [(f.value, f.unit) for f in composer_line_figures.of(line)] == held


def test_a_run_is_dated_by_the_day_it_names():
    made = clock.wall().replace(year=2026, month=12, day=17, hour=12)  # a Thursday
    entry = Entry(id=1, content="Ran 5 km in 29 min on Tuesday", created_at=made)
    assert str(run_records.runs_of(entry)[0].day) == "2026-12-15"


@pytest.mark.parametrize("text, said", [("iCloud is dear", "iCloud is dear"), ("eBay order", "eBay order"), ("milk", "Milk"), ("", "")])
def test_a_name_that_starts_small_opens_a_sentence_as_it_is(text, said):
    assert realise.opening(text) == said


SHOES = [(9, "Ran 5 km"), (4, "Bought running shoes for $140"), (6, "Signed up for the harbour run, $35")]


def test_a_list_of_notes_is_put_in_any_order_and_keeps_its_notes(notebook):
    """Each ask is over the two notes listed first, not over the whole notebook or the one note the last turn named."""
    said = notebook(SHOES)("list my notes about running", "which is newest?", "sort them by words", "sort them by title", "sort them by date", "total them")
    assert said[1].startswith("[Bought running shoes"), said
    assert all(line.count("[") == 2 and "Ran 5 km" not in line for line in said[2:5]), said
    assert said[2].index("harbour") < said[2].index("shoes") and said[3].index("shoes") < said[3].index("harbour"), said
    assert said[4].index("harbour") < said[4].index("shoes"), said
    assert said[4].count("words") == 0, said
    assert said[5] == "2 amounts add up to $175.", said


def test_an_answer_of_one_line_is_the_only_one(notebook):
    said = notebook([(9, "Pottery course on Tuesdays, $90")])("tell me about the pottery course", "which is newest?", "total them")
    assert said[1:] == ["There is only the one: Pottery course on Tuesdays, $90."] * 2, said


def test_a_thing_the_notes_do_not_hold_is_not_priced_from_an_older_note(notebook):
    said = notebook([(9, "Born in 1994, passport renewed for $90")])("how old am I?", "tell me about the pottery course", "how much will it cost", "for how long")
    assert "will the" not in said[2] and "1994" not in said[2] + said[3], said


def test_a_list_of_figures_is_averaged_and_counted_by_the_year(notebook):
    said = notebook(NOTES)("what are my subscriptions", "what's that a year", "how many are under 5", "average?", "average number of words per note")
    assert said[1] == "401.76 a year: 33.48 times 12.", said
    assert said[2].startswith("One of those 3 is under 5:") and "iCloud" in said[2], said
    assert said[3] == "The average of the 3 is 11.16.", said
    assert "words" in said[4], said
    assert "words" in notebook([])("average?")[0]


def test_how_far_in_total_adds_the_runs_listed(notebook):
    assert notebook(RUNS)("list my runs", "which was longest", "how far in total")[-1] == "Together they come to 13 km in 1:12:00."


def test_the_nights_away_and_an_exam_the_note_calls_a_final(notebook):
    said = notebook(NOTES)("tell me about the trip to Lisbon", "how long am I away", "when's my stat1070 exam")
    assert said[1].startswith("7 nights, from 9 January"), said
    assert "22 January" in said[2], said


def test_a_choice_among_several_is_not_held_to_the_last_note_named(notebook):
    films = [(9, "# Arrival\n\nFilm by Denis Villeneuve. Slow, strong on the mood."), (6, "# Heat\n\nWatched with Sam. Better than Arrival on the ending, weaker on the mood.")]
    said = notebook(films)("what do I know about Arrival", "which is better")
    assert "Heat" in said[1], said


@pytest.mark.parametrize(("asked", "leans"), [("which is better on the how", False), ("which was the cheapest", False), ("which is it better with", True), ("what time", True)])
def test_a_choice_leans_on_no_one_note(asked, leans):
    assert composer_dialogue.refers_back(asked) is leans
