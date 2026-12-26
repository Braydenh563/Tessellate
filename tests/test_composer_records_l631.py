"""L-chat-631: one query engine over every table, asked in any wording, the same answer with the model on.

The owner: "like an sql database where I can ask for details in whatever wording and exact specifications".
Each test pins the sentence that leads the answer and the rows it lists, on the 1212 seed plus the third
reporting-service note (tests/test_composer_decisions_l627.py).
"""

from __future__ import annotations

import re

import pytest

from tests.test_composer_decisions_l627 import _book
from tests.test_chat_quiz_route_l283 import _chat


@pytest.fixture(params=["none", "model"])
def ask(request, session, monkeypatch):
    """Ask with no model, or with a model up (decision 75: the same answer)."""
    if request.param == "model":
        request.getfixturevalue("fake_ollama")
        client = request.getfixturevalue("ai_client")
    else:
        client = request.getfixturevalue("client")
    ids = _book(session, monkeypatch)
    return lambda q: _chat(client, q)["text"], ids, session


def _items(said: str) -> list[str]:
    return [line for line in said.splitlines() if line.startswith("- ")]


def _rows(said: str) -> list[str]:
    return [line for line in said.splitlines() if line.startswith("| ") and not line.startswith("| ---")][1:]


@pytest.mark.parametrize(("question", "lead", "count"), [
    ("show me the last 12 notes I wrote", "Your twelve newest notes:", 12),
    ("the 5 oldest notes", "Your five oldest notes:", 5),
    ("notes tagged running", "Here are your two notes tagged #running, newest first:", 2),
    ("notes containing 'Postgres'", "Two notes containing “Postgres”, newest first:", 2),
    ("notes with more than 20 words, oldest first", "Three notes with over 20 words, oldest first:", 3),
    ("the first 2 notes about running", "Your two oldest notes about running:", 2),
    ("notes tagged gym sorted by words", "You have 2 notes tagged gym, longest first:", 2),
    ("decisions sorted by subject", "Six decisions, by subject:", 6),
])
def test_a_list_in_any_wording(ask, question, lead, count):
    said = ask[0](question)
    assert said.startswith(lead), said
    assert len(_items(said)) == count, said


def test_skip_then_the_next_few(ask):
    said = ask[0]("skip the first 2 and show me the next 3 notes")
    newest = _items(ask[0]("show me the last 12 notes I wrote"))
    assert said.startswith("Notes 3 to 5, newest first:"), said
    #: The same three notes: the list of the newest says each one's length and category too (L-chat-3660).
    assert [i.split(")")[0] for i in _items(said)] == [i.split(")")[0] for i in newest[2:5]]


def test_sorted_by_is_a_sort_not_a_group(ask):
    subjects = [re.search(r"\(\d+ \w+, ([^,]+),", i).group(1).lower() for i in _items(ask[0]("decisions sorted by subject"))]
    assert subjects == sorted(subjects)


@pytest.mark.parametrize(("question", "lead", "headers", "count"), [
    ("the last 3 notes as a table with date, title and category", "Your three newest notes:", ["Date", "Title", "Category"], 3),
    ("notes in category Books as a table", "Three notes in Books, newest first:", None, 3),
])
def test_a_table_with_the_columns_asked(ask, question, lead, headers, count):
    said = ask[0](question)
    assert said.startswith(lead), said
    if headers:
        assert [h.strip() for h in said.split("\n| ")[0].split("\n")[-1].strip("| ").split("|")] == headers or f"| {' | '.join(headers)} |" in said
    assert len(_rows(said)) == count, said


@pytest.mark.parametrize(("question", "lead"), [
    ("categories as a table", "Twelve categories, most notes first:"),
    ("tags by notes as a table", "18 tags, most notes first:"),
])
def test_tags_and_categories_rank_by_notes(ask, question, lead):
    said = ask[0](question)
    assert said.startswith(lead), said
    notes = [int(r.strip("| ").split("|")[-1]) for r in _rows(said)]
    assert notes == sorted(notes, reverse=True) and notes[0] >= 5


def test_top_three_tags(ask):
    said = ask[0]("top 3 tags")
    #: The records table's own sentence since "most" has one wording for tags and categories (2026-12-26).
    assert said.startswith("The three tags with the most notes:"), said
    assert "social" in said.split("\n")[2]


@pytest.mark.parametrize(("question", "said"), [
    #: The ask box's own sentences since w-stats-1222 (one count for both): the same numbers, in its words.
    ("how many notes tagged cloud", ["4", "cloud"]),
    ("average words of my notes tagged books", ["11.7|12", "3"]),
])
def test_counts_and_aggregates(ask, question, said):
    got = ask[0](question)
    assert all(re.search(rf"\b(?:{one})\b", got) for one in said), got


@pytest.mark.parametrize(("question", "lead"), [("notes by month", "Your notes by month:"), ("count my notes by category", "Your notes by category, most first:")])
def test_grouped_counts(ask, question, lead):
    said = ask[0](question)
    assert said.startswith(lead) and len(_items(said)) >= 3, said


def test_by_meaning(ask):
    said = ask[0]("notes about cloud computing oldest first")
    assert said.startswith("Three notes about cloud computing, oldest first:"), said


def test_a_join_names_the_linked_notes(ask):
    from tessellate.core.database import EntryLink

    say, ids, session = ask
    from tessellate.core.database import Entry

    before = session.query(Entry).filter(Entry.content.like("Changed my mind%")).one().id
    session.add(EntryLink(source_entry_id=ids["third"], target_entry_id=before, reason="follows"))
    session.commit()
    said = say("notes tagged reporting with their links")
    assert said.startswith("Three notes tagged reporting, newest first:"), said
    first, second, third = _items(said)
    assert "links: “Changed my mind" in first and "links: “Back to MongoDB" in second, said
    assert "links" not in third, said


@pytest.mark.parametrize(("question", "said"), [
    ("how many notes do I have", "You have 37 notes."),
    ("how many notes in the Health category", "You have 6 notes in Health."),
])
def test_the_older_readers_keep_their_questions(ask, question, said):
    #: A short count names its notes after the figure.
    assert ask[0](question).startswith(said)
