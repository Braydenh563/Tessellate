"""L-chat-802: capability asks aimed at the persona are answered, and a persona's goodbye is a farewell, not a rally cry."""

from __future__ import annotations

import re

import pytest

from tessellate.ai import capability, persona_smalltalk
from tessellate.ai import persona_voices as pv

ASKS = ("what can the coach do", "what can the pirate do", "what can atlas do", "list your abilities", "show me your skills", "what can the assistant do")
NOT_ASKS = ("what can I do tonight", "what can the dentist do for my tooth", "list my notes", "what can they do")
RALLY = ("huddle up", "go get it", "game face", "let's go", "let us go", "lock in", "stay hungry")
BLENDS = [(n,) for n in pv.NAMES] + [("pirate", "tired"), ("coach", "warm"), ("grumpy", "pirate")]


@pytest.mark.parametrize("question", ASKS)
def test_a_capability_ask_aimed_at_the_persona_is_a_capability_ask(question: str) -> None:
    assert capability.asks(question), question


@pytest.mark.parametrize("question", NOT_ASKS)
def test_other_questions_are_not(question: str) -> None:
    assert not capability.asks(question), question


def test_no_goodbye_line_of_any_voice_is_a_rally_cry() -> None:
    bad = [(names, line) for names in BLENDS for line in persona_smalltalk.lines("bye", names) if any(r in line.lower() for r in RALLY)]
    assert bad == []


def test_every_voice_still_has_a_goodbye() -> None:
    assert [names for names in BLENDS if not persona_smalltalk.lines("bye", names)] == []


def test_no_thanks_line_splices_an_interjection_before_a_fragment() -> None:
    """"Observe, any time, team." was an interjection comma-spliced to a fragment (L-chat-759, same frames)."""
    import re

    bad = [(names, line) for names in BLENDS for line in persona_smalltalk.lines("thanks", names) if re.match(r"^\w+, any time\b", line, re.I) and not line.startswith("Any time")]
    assert bad == []


def test_no_built_line_splices_a_stance_after_a_connective() -> None:
    """"I sorted the records, so and that's that." (L-chat-759): built lines are whole sentences, no `, so` / `, and` joins."""
    from tessellate.ai import persona_build

    bad = [(n, k, line) for n in BLENDS for k in ("open", "close") for line in persona_build.built(k, n) if re.search(r"^I [^,.]+, (?:so|and) ", line)]
    assert bad == []
