"""The tone line of a prompt follows the persona (L-chat-788).

The friendly default ("warm, a little curious") is Atlas's voice. Another persona's own prompt sets its voice, so
it gets the neutral rules instead, never two voices at once.
"""

from __future__ import annotations

#: What a persona other than Atlas gets in place of the friendly line.
NEUTRAL_STYLE_HINT = "Keep it brief and plain."


def style_hint_for(style: str, persona: str, hints: dict[str, str], default_persona: str) -> str:
    """The tone line for this style and persona prompt; the caller (`librarian`) hands in its own tables."""
    hint = hints.get(style, hints["friendly"])
    other_voice = persona.strip() != default_persona.strip()
    return NEUTRAL_STYLE_HINT if hint == hints["friendly"] and other_voice else hint
