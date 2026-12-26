"""Composer audit 2026-12-12 row 1 (L-chat-470): any word of the question
could pick the lead note, so the defining note lost. "which run was faster"
led with "you run functions" (Serverless), "how has my running changed" with
"Changed my mind", "what do I know about coffee" with a tea note, and a
"we use Postgres, not MongoDB, for ..." sentence was read as a list of three.
Fixed clock."""

from __future__ import annotations

from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat

NOTES = [
    ("Tech", "cloud", "# Serverless\n\nServerless means you run functions without managing servers. AWS Lambda bills per call."),
    ("Health", "running", "Ran 5km in 27:40 along the river."),
    ("Health", "running", "Ran 5km in 29:10. Knee hurt a bit."),
    ("Work", "reporting", "# Reporting service\n\nChanged my mind: we use Postgres, not MongoDB, for the reporting service."),
    ("Travel", "japan", "Kyoto: Fushimi Inari at sunrise, Arashiyama bamboo grove, tea ceremony in Gion."),
]


def _seed(session):
    for category, tag, body in NOTES:
        manager.create_entry(session, body, category, tags=[tag])
    session.commit()


def test_a_note_filed_under_the_subject_leads_one_that_only_uses_its_word(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _seed(session)
    for question in ("which run was faster", "how has my running changed"):
        said = _chat(client, question)["text"]
        assert "Serverless" not in said and "Postgres" not in said, (question, said)
        assert "5km" in said, (question, said)


def test_a_drink_is_not_another_drink(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _seed(session)
    assert "Kyoto" not in _chat(client, "what do I know about coffee")["text"]
    assert "tea ceremony" in _chat(client, "what do I know about tea")["text"]


def test_a_sentence_with_commas_is_not_a_list(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    _seed(session)
    said = _chat(client, "why not mongodb")["text"]
    assert not said.startswith("Three"), said
    assert "not MongoDB, for the reporting service" in said, said


PEOPLE = [
    ("Work", "meetings", "# 1:1 with Dana\n\nDana asked for the roadmap by Friday."),
    ("Work", "meetings", "# Standup notes\n\nDana wants the release notes. Raj mentioned the team is short of testers."),
    ("Personal", "fitness", "Climbing with Jonas on Saturday."),
    ("Kitchen", "baking", "# Pancakes\n\n1 cup flour, 1 egg, 1 cup milk."),
]


def test_who_do_i_mention_most_counts_the_whole_notebook(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for category, tag, body in PEOPLE:
        manager.create_entry(session, body, category, tags=[tag])
    session.commit()
    said = _chat(client, "who do I mention most")["text"]
    assert said.startswith("Dana comes up most, in two notes."), said
    assert "Jonas" in said and "Raj" in said, said


def test_a_world_question_does_not_show_a_note_sharing_one_small_word(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for category, tag, body in PEOPLE:
        manager.create_entry(session, body, category, tags=[tag])
    session.commit()
    assert "Pancakes" not in _chat(client, "who won the world cup")["text"]


def test_what_have_i_finished_reads_ticked_reminders_not_a_finish_todo(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    manager.create_entry(session, "Finish the double degree units by June.", "Study", tags=["uni"])
    session.commit()
    said = _chat(client, "what have I finished")["text"]
    assert "double degree" not in said, said
    assert "ticked off" in said, said
