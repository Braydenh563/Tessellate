"""L-chat-770: a persona whose prompt has no cue gets plain Atlas voice, never a hashed role-play."""

from __future__ import annotations

import pytest

from tessellate.ai import greeting_voice as gv

PROMPTS = ("Answer my questions.", "Be brief.", "Reply in English.", "You are a helper.", "Use the notes.")
NAMES = ("Bob", "Zyx", "Fluffy", "Ziggy", "Q", "Pebble", "Mochi", "Dave")


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("prompt", PROMPTS)
def test_no_cue_is_plain_atlas_with_no_name_in_the_lines(name: str, prompt: str) -> None:
    voice = gv.voice_of(prompt, name)
    assert voice.names == ("atlas",)
    assert voice.who == ""
