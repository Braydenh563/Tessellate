"""L-chat-338 (composer audit 2026-12-06, #22): "what's Dr Chen's email" reads the "Email <address>" line of the note."""

from __future__ import annotations

import re

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask


def _said(client, question: str) -> str:
    return _ask(client, question, use_tools=False, notes_only=True, answer_from="notes")["text"]


def test_an_email_line_is_found_and_no_nothing_answers_prefix(client, session):
    manager.create_entry(session, "# Dr Chen\n\nEmail amy.chen@uni.example\nOffice hours are Thursday 2pm to 4pm in K17.")
    session.commit()
    said = _said(client, "what's Dr Chen's email")
    assert "amy.chen@uni.example" in said, said
    assert "Nothing in these notes answers that" not in said and "I answer from your notes" not in said, said


def test_a_found_answer_with_a_possessive_name_has_no_boilerplate(client, session):
    manager.create_entry(session, "# Dr Chen\n\nOffice hours are Thursday 2pm to 4pm in K17.")
    session.commit()
    said = _said(client, "what are Dr Chen's office hours")
    assert "Thursday 2pm to 4pm" in said and "Nothing in these notes answers that" not in said, said


BOOK = "# Thinking, Fast and Slow\n\nKahneman's book on two systems of thought. System 1 is fast and intuitive."


def test_the_askers_own_thinking_never_lands_on_a_book_title(client, session):
    """"what was I thinking" is how the question is put, not its subject: it quoted the book's note."""
    manager.create_entry(session, BOOK)
    manager.create_entry(session, "# Groceries\n\nMilk, eggs, bread.")
    session.commit()
    for question in ("what was I thinking", "what do I think", "what am I thinking"):
        said = _said(client, question)
        assert not said.startswith(("You wrote this", "Here is what I found", "What your notes have")) and "From your **Thinking" not in said, (question, said)


def test_a_question_that_names_the_book_still_finds_it(client, session):
    manager.create_entry(session, BOOK)
    manager.create_entry(session, "# Groceries\n\nMilk, eggs, bread.")
    session.commit()
    for question in ("what do I think about thinking fast and slow", "what are my notes on thinking"):
        assert "two systems of thought" in _said(client, question), question


def test_search_terms_drop_only_the_askers_own_thinking():
    from tessellate.search.query import search_terms, understand

    assert search_terms("what was I thinking") == [] and search_terms("what do I think about Lisbon") == ["lisbon"]
    assert "thinking" in search_terms("notes on thinking fast and slow")
    assert search_terms(understand("what do I think").subject) == []


_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")


def test_where_else_to_look_is_said_once_and_only_with_no_answer(client, session):
    manager.create_entry(session, "# Dentist\n\nCheck-up booked for the 21st.")
    session.commit()
    #: What the notes and the app do not hold names the web search, the way to get it, in place of a list of what the app does.
    for question in ("what is the weather", "what is the stock price of apple"):
        said = _LINK.sub(r"\1", _said(client, question))  # the words, linked or not
        assert said.count("Turn on web search") == 1 and "I answer from your notes" not in said, said
    found = _said(client, "when is the dentist")
    assert "Turn on web search" not in found and "I answer from your notes" not in found, found
    #: An act the app has no tool for says its own limit and the nearest thing it can do, not the tour (L-chat-8402; L-chat-8503, "no stock lines").
    ordered = _said(client, "order me a pizza")
    assert "can't place orders" in ordered and "put it on a list or remind you" in ordered and "I answer from your notes" not in ordered, ordered
