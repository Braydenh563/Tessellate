"""Runs the endpoint: while locked, /tasks shows a chat run's question as the placeholder, as the stored copy does (L-general-973)."""

from __future__ import annotations

import pytest

from tessellate.core import question_seal, vault

from tests.test_question_seal_review_637 import CANARY, PASS, _stream

WORD = "ZEBRAQUARTZ3"


@pytest.fixture
def open_vault(session):
    vault.close()
    vault.create(session, PASS)
    session.commit()
    yield
    vault.close()


def test_locked_the_run_history_does_not_say_the_question(ai_client, fake_ollama, open_vault):
    fake_ollama.librarian_reply = "Nothing found."
    _stream(ai_client, CANARY)
    assert WORD in ai_client.get("/tasks").text  # the key is loaded: the screen keeps the words
    vault.close()
    body = ai_client.get("/tasks").text
    assert WORD not in body
    assert question_seal.TURN_HIDDEN in body
