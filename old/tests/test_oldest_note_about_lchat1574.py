"""L-chat-1574: slash.py's inferred "oldest" pattern leaves a sentence with a topic to the search.
Fixed clock."""
from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai import slash
from tessellate.core import clock
from tests._clock import pin_clock
from tests.test_show_me_something_lchat1649 import _ask, _note

NOW = datetime(2026, 12, 20, 12, 0)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    pin_clock(monkeypatch, NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


@pytest.mark.parametrize("said", ["what is my oldest note about pottery", "which is the oldest note I wrote about pottery", "oldest notes on pottery"])
def test_a_topic_is_not_read_as_the_notebooks_oldest(said):
    assert slash.infer(said) is None


@pytest.mark.parametrize(("said", "arg"), [("what is my oldest note", "1"), ("show my 3 oldest notes", "3")])
def test_the_plain_ask_still_lists_the_oldest(said, arg):
    assert slash.infer(said) == ("oldest", arg)


def test_the_answer_is_about_the_topic(client, session):
    _note(session, "# Garden shed\n\nPaint the shed.", datetime(2025, 1, 5))
    _note(session, "# Pottery glaze\n\nCeladon glaze test on the pottery wheel.", datetime(2025, 6, 5))
    _note(session, "# Pottery wheel\n\nBought a pottery wheel.", datetime(2026, 3, 5))
    said = _ask(client, "what is my oldest note about pottery")
    assert "Pottery glaze" in said and "Garden shed" not in said
