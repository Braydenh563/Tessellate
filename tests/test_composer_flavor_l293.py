"""Playful and Plain answer voices with no model (L-chat-293): the composer words its connecting phrases
differently from Natural and Professional, and what it quotes, counts and cites stays the same."""

from __future__ import annotations

import re
from datetime import date

import pytest

from tessellate.ai import composer, composer_flavor, composer_tables
from tessellate.ai.composer_phrases import PHRASES

NOTES = [
    {"id": 1, "title": "Boiler service", "content": "# Boiler service\n\nBook the engineer for March. The boiler code is 4471.",
     "created_at": "2026-03-01T09:00:00", "tags": [], "category": "Life"},
    {"id": 2, "title": "Gym log", "content": "# Gym log\n\nSquats 5x5 on Monday.", "created_at": "2026-03-02T09:00:00", "tags": [], "category": "Health"},
]
TODAY = date(2026, 12, 5)
QUOTE = "Book the engineer for March. The boiler code is 4471."


def _say(question: str, register: str = "", voice: str = "natural") -> str:
    return composer.compose(question, NOTES, today=TODAY, voice=voice, register=register)["text"]


def test_the_four_answer_voices_say_the_same_question_in_different_words():
    said = {r: _say("what do I know about the boiler", r) for r in ("", "playful", "plain")}
    assert len(set(said.values())) == 3, said
    assert said["playful"].startswith("Here is what your notes say, fresh off the page: ")
    assert said["plain"].startswith("Your notes say: ")


@pytest.mark.parametrize("register", ["playful", "plain"])
def test_what_is_quoted_and_cited_does_not_change(register):
    base, flavoured = _say("what do I know about the boiler"), _say("what do I know about the boiler", register)
    assert QUOTE in base and QUOTE in flavoured
    assert "**Boiler service**" in flavoured
    assert composer.compose("what do I know about the boiler", NOTES, today=TODAY, register=register)["grounding"] == \
        composer.compose("what do I know about the boiler", NOTES, today=TODAY)["grounding"]


@pytest.mark.parametrize("register", ["playful", "plain"])
def test_a_flavour_is_the_same_every_time_and_leaves_the_registers_alone(register):
    assert _say("what do I know about the boiler", register) == _say("what do I know about the boiler", register)
    assert composer_flavor.REGISTER.get() == "", "the register is set for one compose call only"
    assert _say("what do I know about the boiler") == _say("what do I know about the boiler", "")


def test_professional_stays_professional_under_a_flavour_free_register():
    assert "As documented in your notes" in _say("what do I know about the boiler", "", "professional")


def test_every_flavoured_line_is_a_real_key_with_the_original_shape_and_clean_copy():
    for flavor, table in composer_flavor._LINES.items():
        for key, texts in table.items():
            assert key in composer_tables.VOICE_VARIANTS["natural"], f"{flavor} {key}"
            canonical = PHRASES[key]
            assert len(set(texts)) == len(texts) >= 3, (flavor, key)
            for text in texts:
                assert text[-1:].isspace() == canonical[-1:].isspace(), (flavor, key, text)
                assert text[:1].isspace() == canonical[:1].isspace(), (flavor, key, text)
                assert "!" not in text and "\u2014" not in text and "\u2013" not in text and "oops" not in text.lower(), text
                assert re.match(r"^\s*[A-Z]", text), (flavor, key, text)
                assert "  " not in text
                assert not re.search(r"\d", text), "a phrase says nothing measured"


def test_a_flavoured_key_is_registered_for_the_phrasebook_checks():
    for name, text in composer_flavor.EXTRA.items():
        assert PHRASES[name] == text


def test_the_persona_cue_playful_flavours_too():
    assert _say("what do I know about the boiler", "playful") != _say("what do I know about the boiler", "formal")
