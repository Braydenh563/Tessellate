"""What the notes know of the person a gift is for leads the ideas (L-chat-8402)."""

from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest

from tessellate.ai import ask_for_whom
from tessellate.ai.composer_draft_plans import day_named

TODAY = datetime.date(2026, 12, 26)
NOTES = [SimpleNamespace(id=3, content="# Nan's birthday\n\nNan's birthday is 4 February. She likes jigsaws."), SimpleNamespace(id=4, content="Rang nan about the roof")]


@pytest.fixture(autouse=True)
def _notes(monkeypatch):
    monkeypatch.setattr(ask_for_whom.chat_pool_repo, "containing_text", lambda _s, word, _n: [n for n in NOTES if word in n.content.lower()])


@pytest.mark.parametrize("ask", ["gift ideas for nans birthday", "what should i get my nan for her birthday", "ideas for nan's birthday, and how long have i got"])
def test_what_they_like_and_the_day_lead(ask):
    said = ask_for_whom.known(None, ask, TODAY, day_named)
    assert said.startswith("Start from this: “She likes jigsaws”. The birthday is 4 February, 40 days away, from your [Nan's birthday](#/notes/3) note.")


@pytest.mark.parametrize("ask", ["gift ideas for my dad", "ideas for a blog", "how do i make pancakes", "what should i get for tea"])
def test_a_person_no_note_tells_of_adds_nothing(ask):
    assert ask_for_whom.known(None, ask, TODAY, day_named) == ""
