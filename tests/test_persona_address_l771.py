"""L-chat-771: one way to call the user per chat; the role that owns an address owns the sign-off too."""

from __future__ import annotations

from tessellate.ai import persona_build, persona_vary
from tessellate.ai import persona_voices as pv
from tessellate.ai.greeting_voice import Voice

BLENDS = [(n,) for n in pv.NAMES] + [("pirate", "warm"), ("coach", "warm"), ("tired", "pirate")]


def test_a_chat_has_one_address_in_every_voice() -> None:
    bad = []
    for names in BLENDS:
        for chat in range(8):
            _, (_calls, addresses) = persona_vary.for_voice(f"chat {chat}", Voice(names=names))
            if len(addresses) > 1:
                bad.append((names, chat, addresses))
    assert bad == []


def test_a_blend_takes_its_address_from_one_role_only() -> None:
    for names in (("pirate", "warm"), ("coach", "warm")):
        owner = next(n for n in names if n in pv.ROLES)
        _, own = persona_build.voice_parts((owner,))
        for chat in range(8):
            _, (_c, got) = persona_vary.for_voice(f"chat {chat}", Voice(names=names))
            assert set(got) <= set(own) or not got
