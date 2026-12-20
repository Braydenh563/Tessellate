"""L-general-582 (owner, 2026-12-14): "Hush, post-lunch, Brayden." had two commas.

The banner adds the name after the server's phrase, so a phrase with no address of its own that already
holds a comma ("Hush, post-lunch") ended with two. Every persona's welcome, in every time of day, now reads
with at most one comma once the name is on it.
"""

from __future__ import annotations

import pytest

from tessellate.ai import address, persona_build, persona_frames, persona_voices
from tessellate.ai.persona_moods import MOODS
from tessellate.ai.persona_roles import ROLES

NAMES = sorted({*ROLES, *MOODS})
SLOTS = sorted(persona_frames.TIMES)


def _commas_with_name(line: str) -> int:
    phrase, append = address.one_address(line.rstrip(".!?"), "Brayden", True)
    return (phrase + (", Brayden" if append else "")).count(",")


@pytest.mark.parametrize("slot", SLOTS)
def test_every_voice_welcome_has_at_most_one_comma_with_the_name(slot) -> None:
    for name in NAMES:
        for line in persona_voices.slot_lines(name, slot):
            assert _commas_with_name(line) <= 1, (name, slot, line)


def test_every_blended_welcome_has_at_most_one_comma_with_the_name() -> None:
    for slot in SLOTS:
        for a in NAMES[:12]:
            for line in persona_build.greetings((a,), slot):
                assert _commas_with_name(line) <= 1, (a, slot, line)


def test_the_time_phrase_after_an_interjection_is_its_own_sentence() -> None:
    assert persona_voices.fill("{i0}. {T}", ROLES["pirate"], "post-lunch") .endswith(". Post-lunch")
