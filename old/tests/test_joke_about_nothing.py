"""A joke about a thing no note holds is small talk, and says so."""

from __future__ import annotations

import re

import pytest

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask
from tests.test_phrasing_real_1111 import _fixed_now, notebook  # noqa: F401

@pytest.mark.parametrize("question", ["tell me a joke about cats", "tell me something funny about politics"])
def test_a_joke_about_a_thing_no_note_holds_says_so(client, notebook, question):  # noqa: F811
    text = _ask(client, question)["text"]
    assert re.search(r"I have no joke about (?:cats|politics)", text), text
    assert "Your note" not in text and "From your" not in text


def test_a_saved_joke_about_a_held_subject_is_still_told(client, session, notebook):  # noqa: F811
    manager.create_entry(session, "The scarecrow joke: he was outstanding in his field.", category_name="Fun")
    session.commit()
    text = _ask(client, "tell me a joke about the scarecrow")["text"]
    assert "I have no joke" not in text
