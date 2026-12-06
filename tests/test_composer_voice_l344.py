"""L-chat-344 (composer audit 2026-12-06, #28): people come from a people check, one self-description, no retry copy on a first turn."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

from tessellate.ai import composer_entity, composer_smalltalk


def _view(content: str, title: str = ""):
    return SimpleNamespace(id=1, note={"content": content}, title=title, written=date(2026, 11, 1))


def test_beside_names_skip_ordinary_words_and_title_words():
    found = [
        (_view("Sat with Daniel and Clear Fast today, Priya read Thinking, Fast and Slow", "Thinking, Fast and Slow"), None),
        (_view("Walked with Daniel and Amy to Clear lake", "Walk"), None),
    ]
    said = composer_entity.card("Priya", found, date(2026, 12, 6))
    assert "Clear" not in said and "Fast" not in said and "Daniel" in said, said


def test_a_first_turn_confusion_is_not_a_retry():
    said = composer_smalltalk.social("hmm", "smalltalk", previous="", last_question="")
    assert "clumsy" not in said and "redo" not in said


def test_one_self_description():
    for line in composer_smalltalk.SOCIAL["about_app"] + composer_smalltalk.SOCIAL["who"]:
        assert "I'm Atlas." not in line and "Atlas here" not in line, line
