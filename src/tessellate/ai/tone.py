"""The tone line of a prompt follows the persona (L-chat-788).

The friendly default ("warm, a little curious") is Atlas's voice. Another persona's own prompt sets its voice, so
it gets the neutral rules instead, never two voices at once.
"""

from __future__ import annotations

import importlib
#: What a persona other than Atlas gets in place of the friendly line.
NEUTRAL_STYLE_HINT = "Keep it brief and plain."


def style_hint_for(style: str, persona: str) -> str:
    """The tone line for this style and persona prompt."""
    librarian = importlib.import_module("tessellate.ai.librarian")  # by name: librarian imports this module

    hint = librarian.STYLE_HINTS.get(style, librarian.STYLE_HINTS["friendly"])
    other_voice = persona.strip() != librarian.DEFAULT_PERSONA.strip()
    return NEUTRAL_STYLE_HINT if hint == librarian.STYLE_HINTS["friendly"] and other_voice else hint
