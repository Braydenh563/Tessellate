"""L-world-class-937: the Statistics page's Ask box and the Ask tab share one
pair of counting answerers (notebook_stats.answer_chat with the clock, then activity_ask.answer) ("how many notes did I write on
Tuesday", "what did I do last week"), so the Statistics box no longer says it
did not catch a question the Ask tab answers with no model. The miss line
names what the box counts."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from tessellate.ai import activity_ask, notebook_stats, stats_ask, stats_say
from tessellate.core import deps
from tessellate.core.database import Entry

#: A Wednesday; the Tuesday before it has two notes.
NOW = datetime(2026, 10, 14, 15, 0, tzinfo=timezone.utc)


@pytest.fixture
def seeded(client):
    with deps.get_db().session() as session:
        for day, text in ((13, "Tuesday plan for the garden"), (13, "Tuesday call notes"), (6, "Older note")):
            session.add(Entry(content=text, tags=json.dumps(["idea"]), created_at=datetime(2026, 10, day, 11, 0, tzinfo=timezone.utc)))
        session.commit()
        yield session


@pytest.mark.parametrize("question", ["what did I do yesterday", "what did I do last week", "what did I do on Tuesday"])
def test_an_activity_question_is_answered_on_the_statistics_page(seeded, question):
    """Intent moved (owner, 2026-12-22): the Statistics box answers in figures, each opening its notes, where it wrote
    Chat's list out with the links as text. The number of notes is the one Chat's list has."""
    answer = stats_ask.ask(question, seeded, NOW, {"features": [], "unused_days": 90})
    tab = notebook_stats.answer_chat(question, seeded, None, NOW) or activity_ask.answer(question, seeded, NOW)
    assert answer.kind == "summary" and answer.value == tab.text.count("](#/notes/") > 0, answer.text
    assert answer.facts[0]["count"] == answer.value and answer.facts[0]["opens"]["thing"] == "notes"


def test_a_days_change_is_set_against_the_day_before(seeded):
    """ "2 notes more than in 12 October"."""
    answer = stats_ask.ask("what did I do yesterday", seeded, NOW, {"features": [], "unused_days": 90})
    assert "than on 12 October" in answer.text


def test_a_count_on_a_day_is_chats_count(seeded):
    """The words around it are each box's own; the number is one reader's (`stats_say.reply`)."""
    question = "how many notes did I write on tuesday"
    answer = stats_ask.ask(question, seeded, NOW, {"features": [], "unused_days": 90})
    assert answer.value == 2 and answer.text == "You wrote 2 notes on Tuesday."
    assert stats_say.reply(question, seeded, NOW)[1].value == 2


def test_the_miss_line_names_what_it_counts(seeded):
    answer = stats_ask.ask("what colour is the sky", seeded, NOW, {"features": [], "unused_days": 90})
    assert answer.kind == "none"
    for counted in ("notes", "tags", "reminders", "files"):
        assert counted in answer.text


def test_the_ask_tab_uses_the_same_answerer(seeded, monkeypatch):
    from tessellate.api import chat_service_retrieve

    monkeypatch.setattr(activity_ask, "answer", lambda question, session, now: "shared")
    assert chat_service_retrieve._activity(seeded, "what did I do yesterday") == "shared"
