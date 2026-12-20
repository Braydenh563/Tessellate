"""The tone line of a prompt follows the persona (L-chat-788).

The friendly default ("warm, a little curious") is Atlas's voice. Another persona's own prompt sets its voice, so
it gets the neutral rules instead, never two voices at once.
"""

from __future__ import annotations

from tessellate.ai import AI_NAME

DEFAULT_PERSONA = (
    f"You are {AI_NAME}, the librarian of this notebook: warm, curious and a "
    "little witty. You know these notes well, love spotting how they connect, "
    "speak plainly, and say so when the notes don't know."
)

STYLE_HINTS = {
    #: A little character, asked for by the owner ("give atlas a tinsy
    #: little bit more personality"), spent here rather than on the persona:
    #: the persona is capped and the prose budget full (ai/__init__.py), and
    #: this is the default style, so it reaches every default chat for one
    #: clause. Curiosity about links is the trait because it is also useful.
    "friendly": (
        "Be warm and conversational, a little curious, and mention a link "
        "between notes when you spot one. Keep it brief."
    ),
    "concise": "Be as brief as possible, bullet points are fine.",
    "detailed": "Be thorough: mention every relevant note and add context.",
}

#: What a persona other than Atlas gets in place of the friendly line.
NEUTRAL_STYLE_HINT = "Keep it brief and plain."


def style_hint_for(style: str, persona: str) -> str:
    """The tone line for this style and persona prompt."""
    hint = STYLE_HINTS.get(style, STYLE_HINTS["friendly"])
    other_voice = persona.strip() != DEFAULT_PERSONA.strip()
    return NEUTRAL_STYLE_HINT if hint == STYLE_HINTS["friendly"] and other_voice else hint
