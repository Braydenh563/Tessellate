"""L-chat-338 (composer audit 2026-12-06, #22): "what's Dr Chen's email" reads the "Email <address>" line of the note."""

from __future__ import annotations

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
