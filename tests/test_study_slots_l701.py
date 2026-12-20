"""L-chat-701: an ask that is missing what it needs gets one short question with chips, never a guess or a refusal.

A quiz over notes that could fill the longest quiz asks how many questions; "make a plan" names no days and asks which;
a tap on a chip or a typed answer fills the slot and runs the ask. Where the answer is not in doubt (a note with three
questions, "plan my week") nothing is asked."""

from __future__ import annotations

import pytest

from tests._study_asks import seed, turn

COUNT = "How many questions on **your notes**?"


def test_a_quiz_over_a_corpus_asks_how_many_with_chips_and_never_guesses(client, session, monkeypatch):
    seed(session, monkeypatch, corpus=True)
    got = turn(client, "quiz me on my notes", [])
    assert got["text"].startswith(COUNT) and "question 1 of" not in got["text"], got["text"]
    assert got["asks"] == [f"Quiz me on your notes with {n} questions" for n in (6, 10, 12)], got["asks"]


def test_a_chip_answer_runs_the_quiz_that_long(client, session, monkeypatch):
    seed(session, monkeypatch, corpus=True)
    history: list[dict] = []
    turn(client, "quiz me on my notes", history)
    got = turn(client, "Quiz me on your notes with 10 questions", history)
    assert "**Quiz on your notes** · question 1 of 10" in got["text"], got["text"]


@pytest.mark.parametrize("typed,total", [("7", 7), ("10 questions", 10), ("all", 12), ("make it 5", 5)])
def test_a_typed_answer_fills_the_slot(client, session, monkeypatch, typed, total):
    seed(session, monkeypatch, corpus=True)
    history: list[dict] = []
    turn(client, "quiz me on my notes", history)
    got = turn(client, typed, history)
    assert f"question 1 of {total}" in got["text"], got["text"]


def test_a_model_running_asks_the_same_question(ai_client, session, monkeypatch):
    seed(session, monkeypatch, corpus=True)
    assert turn(ai_client, "quiz me on my notes", [])["text"].startswith(COUNT)


def test_a_count_in_the_ask_or_a_small_note_is_not_asked(client, session, monkeypatch):
    seed(session, monkeypatch, corpus=True)
    assert "question 1 of 4" in turn(client, "quiz me on my notes with 4 questions", [])["text"]
    seed_small = turn(client, "quiz me on golf", [])["text"]
    assert "How many" not in seed_small and "question 1 of 3" in seed_small, seed_small


def test_a_second_round_does_not_ask_again(client, session, monkeypatch):
    seed(session, monkeypatch, corpus=True)
    history: list[dict] = []
    turn(client, "quiz me on my notes", history)
    turn(client, "6", history)
    turn(client, "stop", history)
    again = turn(client, "Quiz me on your notes", history)
    assert "How many" not in again["text"], again["text"]


@pytest.mark.parametrize("ask", ["make a plan", "build me a study timetable", "create a schedule"])
def test_a_plan_with_no_range_asks_which_days_and_does_not_refuse(client, session, monkeypatch, ask):
    seed(session, monkeypatch, corpus=True)
    got = turn(client, ask, [])
    assert got["text"].startswith("Which days should I plan?"), got["text"]
    assert "needs a model" not in got["text"]
    assert got["asks"] == ["Plan my day", "Plan my week", "Plan next week"]


@pytest.mark.parametrize("answer,heading", [("Plan next week", "next week"), ("tomorrow", "tomorrow"), ("next Monday", "Monday 21 December")])
def test_a_plan_range_chip_or_typed_answer_lays_out_that_range(client, session, monkeypatch, answer, heading):
    seed(session, monkeypatch, corpus=True)
    history: list[dict] = []
    turn(client, "make a plan", history)
    got = turn(client, answer, history)
    assert heading in got["text"] and "Which days" not in got["text"], got["text"]


def test_plan_my_week_names_its_range_so_it_is_not_asked(client, session, monkeypatch):
    seed(session, monkeypatch, corpus=True)
    assert "this week" in turn(client, "plan my week", [])["text"]
    assert "Which days" not in turn(client, "plan a trip to Japan", [])["text"]
