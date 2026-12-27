"""A summary of a tag or a category says every note in it, by its name (L-chat-7404): "summarize everything tagged
running" said three of five, and "quick summary of my health notes" said "about running"."""

from __future__ import annotations

import pytest

from tessellate.ai import stats_ask
from tests import _composer_book as nb
from tests._clock import pin_clock
from tests.test_composer_route_688 import _ask

RUNNING = [n for n in nb.NOTES if "running" in n.tags]
HEALTH = [n for n in nb.NOTES if n.category == "Health"]
WORK = [n for n in nb.NOTES if n.category == "Work"]
ASKED = [
    ("summarize everything tagged running", RUNNING, "tagged running"), ("recap everything tagged running", RUNNING, "tagged running"),
    ("tldr of #running", RUNNING, "tagged running"), ("overview of notes tagged running", RUNNING, "tagged running"),
    ("give me a summary of the running tag", RUNNING, "tagged running"), ("sum up my running notes", RUNNING, "tagged running"),
    ("quick summary of my health notes", HEALTH, "in Health"), ("give me a summary of the health category", HEALTH, "in Health"),
    ("summarise my health category", HEALTH, "in Health"), ("brief me on everything in Health", HEALTH, "in Health"),
    ("can you summarise my Work notes please", WORK, "in Work"), ("catch me up on my Work notes", WORK, "in Work"),
]


@pytest.fixture()
def book(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)


@pytest.mark.parametrize("question,notes,named", ASKED)
@pytest.mark.parametrize("box", [{}, {"notes_only": True, "answer_from": "notes"}])
def test_every_note_of_it_is_said_by_the_sets_name(client, book, box, question, notes, named):
    said = _ask(client, question, **box)["text"]
    head = said.split("\n", 1)[0]
    assert named in head and f" {len(notes)} " in f" {head} ".replace("five", "5").replace("six", "6").replace("seven", "7"), said
    assert sum(line.startswith("- ") for line in said.split("\n")) == len(notes), said
    assert all(n.name in said for n in notes), said
    assert "Old roof quote" not in said and "20 April" not in said, "an archived note was summarised"


def test_a_subject_that_is_no_tag_or_category_is_still_the_composers(client, book):
    assert "tagged" not in _ask(client, "summarise what I know about the Hobart race")["text"].split("\n", 1)[0]


def test_a_topic_read_whole_holds_no_archived_note(session, book):
    from tessellate.api import chat_pool

    held = [e.content for e in chat_pool._filed_under(session, ["work"])] + [e.content for e in chat_pool._widened(session, "summarise what I know about work", [])]  # noqa: SLF001
    assert held and not any(c.startswith("# Old roof quote") for c in held)


@pytest.mark.parametrize("question,notes,named", [(q, n, name) for q, n, name in ASKED if q.startswith("overview")] + [
    ("what is in the running tag", RUNNING, "tagged running"), ("what's in my health category?", HEALTH, "in Health"), ("summary of the running tag", RUNNING, "tagged running"),
])
def test_statistics_lists_the_set_by_its_name(session, book, question, notes, named):
    got = stats_ask.ask(question, session, nb.NOW, {}, nb.NOW.date(), "")
    assert f" {len(notes)} " in got.text and named in got.text, got.text
    assert {n.name for n in notes} <= {t["title"] for t in got.things}, got.things
