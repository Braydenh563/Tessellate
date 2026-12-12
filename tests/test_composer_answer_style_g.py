"""Answer style reaches the built-in writer (owner bug G).

`communication_style` (Friendly, Concise, Detailed) steered only the model's
prompt; with no model every style gave the same text. The composer now takes it
as the default length wish: Concise is the first note alone (what "briefly" in
the question already did), Detailed names more notes, Friendly is unchanged.
A wish in the question still wins, and a style never changes a quoted fact.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tessellate.ai import composer
from tessellate.ai.composer_body import style_length

TODAY = date(2026, 12, 5)
NOW = datetime(2026, 12, 5, 10, 0)
THINGS = ["towel", "bottle", "lock", "card", "shoes", "belt", "gloves", "straps"]
NOTES = [{"id": i, "content": f"The gym visit number {i} went fine. Remember the {w}.", "created_at": f"2026-11-{i + 10:02d}T10:00:00"} for i, w in enumerate(THINGS, 1)]
QUESTION = "what do I know about the gym?"


def _ask(style: str, question: str = QUESTION) -> dict:
    return composer.compose(question, NOTES, today=TODAY, now=NOW, style=style)


def _cited(result: dict) -> set[int]:
    return {row["note_id"] for row in result["grounding"]}


@pytest.mark.parametrize(("style", "wish"), [("concise", "brief"), ("detailed", "full"), ("friendly", ""), ("", ""), ("weird", "")])
def test_style_maps_to_a_length_wish(style, wish):
    assert style_length(style) == wish


def test_three_styles_give_three_texts_with_citations_kept():
    texts = {style: _ask(style) for style in ("friendly", "concise", "detailed")}
    assert len({r["text"] for r in texts.values()}) == 3
    assert len(texts["concise"]["text"]) < len(texts["friendly"]["text"]) < len(texts["detailed"]["text"])
    assert all(r["grounding"] for r in texts.values()), "every style keeps its citations"
    assert len(_cited(texts["concise"])) == 1
    assert _cited(texts["concise"]) <= _cited(texts["friendly"]) <= _cited(texts["detailed"])


def test_friendly_is_the_answer_given_with_no_style():
    assert _ask("friendly")["text"] == composer.compose(QUESTION, NOTES, today=TODAY, now=NOW)["text"]


def test_a_wish_in_the_question_beats_the_style():
    assert _ask("detailed", "briefly, what do I know about the gym?")["text"] == _ask("concise", "briefly, what do I know about the gym?")["text"]


def test_a_dated_question_is_answered_the_same_in_every_style():
    asked = "when did I write about the straps?"
    assert _ask("concise", asked)["text"] == _ask("friendly", asked)["text"]


def test_the_chat_passes_the_preference(monkeypatch):
    from tessellate.api import chat_service_assist

    class Config:
        def get_preference(self, key, default=None):
            return "concise" if key == "communication_style" else default

    class Deps:
        get_config = staticmethod(lambda: Config())

    monkeypatch.setattr(chat_service_assist, "deps", Deps)
    assert chat_service_assist._composer_style() == "concise"
