"""The composer over the measured set (`_composer_asked.py`), in the Chat and the Statistics page's ask box, with no
model: each class keeps at least the share it has reached, on the questions fixed against and on the quarter held back."""

from __future__ import annotations

import os

import pytest

from tests import _composer_asked as asked
from tests import _composer_book as nb
from tests._clock import pin_clock

GROUPS = list(dict.fromkeys(a.group for a in asked.ASKED))
PLACES = [("chat", g) for g in GROUPS] + [("statistics", g) for g in GROUPS if g not in asked.CHAT_ONLY]


@pytest.fixture()
def notebook(session, monkeypatch):
    pin_clock(monkeypatch, nb.NOW)
    nb.add(session)


@pytest.mark.parametrize(("where", "group"), PLACES, ids=[f"{w}-{g}" for w, g in PLACES])
def test_a_class_of_questions(client, notebook, where, group):  # noqa: ARG001
    run = asked.in_chat if where == "chat" else asked.in_statistics
    got = [run(client, a) for a in asked.ASKED if a.group == group]
    if os.environ.get("COMPOSER_SCORES"):
        asked.kept(got, os.environ["COMPOSER_SCORES"])
        return
    assert not [q for g in got for q, _, why in g.turns if why == "LEAK"]


def test_the_set_is_large_and_a_quarter_of_it_is_held_back():
    questions = [q for a in asked.ASKED for q, _ in a.turns]
    assert len(questions) >= 300
    assert 0.15 <= sum(a.held for a in asked.ASKED) / len(asked.ASKED) <= 0.35
