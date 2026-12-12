"""Planning asks answer with lists (L-chat-340, audit composer #24): "am I free on D" lists what is dated on D
(recurring habits too) or says free; "what first" orders by due date. Fixed clock: Friday 30 October 2026."""

from __future__ import annotations

import pytest

import tests._seed_1030 as seed_1030


@pytest.fixture
def ask(client, session, monkeypatch):
    seed_1030.seed(session)
    go = seed_1030.asker(client, monkeypatch)
    return lambda q: go(q)[0]


@pytest.mark.parametrize("question", ["am I free on Wednesday", "do I have time on Wednesday", "are we free on Wednesday"])
def test_free_lists_what_is_dated_on_the_day(ask, question):
    text = ask(question)
    assert "Dentist" in text and "Gym" in text, text
    assert "Not stated explicitly" not in text, text


def test_a_day_with_nothing_is_free(ask):
    text = ask("am I free on Thursday")
    assert "so you look free" in text and "Thursday" in text, text


def test_do_i_have_time_for_the_gym_names_the_day_not_a_note_fragment(ask):
    text = ask("do I have time for the gym on Friday")
    assert "written five weeks ago" not in text, text


@pytest.mark.parametrize("question", ["what should I study first", "what should I do first", "what comes first"])
def test_what_first_orders_by_due_date(ask, question):
    text = ask(question)
    order = [text.find(w) for w in ("Coffee with Anna", "pay rent", "Dentist", "Next check in")]
    assert all(i >= 0 for i in order) and order == sorted(order), text


@pytest.mark.parametrize("said", ["plan my week", "what should I do this weekend", "spread these over the week"])
def test_a_plan_line_places_tasks_not_a_note_title(client, session, monkeypatch, said):
    """L-chat-340: "Tuesday is the lightest day for Shopping list (5)" placed a
    note's title; a unit is now said as a task, its items kept together (Z57)."""
    import re

    seed_1030.seed(session)
    text = seed_1030.asker(client, monkeypatch)(said)[0]
    line = next(p for p in text.split("\n\n") if "spread them" in p or " is the lightest day" in p)
    assert not re.search(r"\w \(\d+\)", line), line
    assert "four items on Shopping list" in line, line
