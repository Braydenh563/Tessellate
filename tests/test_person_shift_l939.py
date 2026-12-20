"""L-chat-939: the shift to "you" touches only the writer's own acts, and a lead pronoun keeps its person."""

from __future__ import annotations

import pytest

from tessellate.ai import composer_subject
from tessellate.entry import manager
from tests._clock import pin_clock
from tests.test_chat_quiz_route_l283 import NOW, _chat


@pytest.mark.parametrize("line", ["Accrued expenses are liabilities", "Prepaid items were assets", "Refunded orders come back to stock"])
def test_a_subject_phrase_is_not_an_act(line):
    assert composer_subject.give_subject(line) == line


def test_a_diary_line_still_gets_its_you():
    assert composer_subject.give_subject("Baked banana bread") == "You baked banana bread"


def test_answers_keep_the_person_and_the_names_casing(client, session, monkeypatch):
    pin_clock(monkeypatch, NOW)
    for category, tag, body in (
        ("Work", "acc", "# Lecture 4\n\nAccrued expenses are liabilities. Prepaid expenses are assets."),
        ("Social", "jess", "# Jess\n\nJess is my friend from uni. Her birthday party is 19 December at The Stables."),
        ("Books", "books", "# James Clear\n\nJames Clear wrote Atomic Habits. James Clear comes up once in my reading list."),
    ):
        manager.create_entry(session, body, category, tags=[tag])
    session.commit()
    assert "You accrued" not in _chat(client, "what do I know about accrued expenses")["text"]
    said = _chat(client, "when is jess's birthday party")["text"]
    assert said.startswith("Jess's birthday party") and "Her birthday" not in said, said
    said = _chat(client, "who is james clear")["text"]
    assert "James Clear comes up once" in said and "James clear" not in said, said
