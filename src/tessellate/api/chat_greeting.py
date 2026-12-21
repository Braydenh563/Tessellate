"""A hello answered in a line: the persona's own small talk and the tapped
casual greeting (INBOX 1749), out of `chat_extra.py` (L624, the 800-line bar)."""

from __future__ import annotations

from tessellate.core import deps
from tessellate.core.config import user_now


def persona_talk(question: str, persona: tuple[str, ...], recent: list[str], seed: str) -> str:
    """Small talk ("hii", "thanks", "how are you", "bye") in the persona's own
    voice, never the person's spelling back (the owner 2026-12-13); "" for Atlas
    or any other turn (`ai/persona_smalltalk`)."""
    from tessellate.ai import composer_smalltalk, persona_smalltalk

    hour = user_now(deps.get_config()).hour
    return persona_smalltalk.line(composer_smalltalk.social_kind(question), persona, question, recent, seed, hour) if persona else ""


def casual_greeting(question: str, voice: str, recent: list[str], seed: str, history: list[dict] | None, persona: tuple[str, ...] = ()) -> str:
    """A tapped hello ("heyy", "yo") answered in a line in the person's own
    register, with no status report, card or link (INBOX 1749); "" for a
    written hello, which keeps the welcome."""
    from tessellate.ai import address, composer_remark, composer_smalltalk, intent, question_noise

    #: A greeting that leads a request ("hey what's been happening?") is the request's, not a hello.
    if intent.classify(question) != intent.SMALLTALK:
        return ""
    if composer_smalltalk.social_kind(question) not in ("greeting", "morning") or composer_remark.register(question) != "casual" or not composer_remark.bare_hello(question):
        return ""
    if said := persona_talk(question, persona, recent, seed):
        return said
    line = composer_remark.casual_hello(question, voice, recent, seed, asked_how=question_noise.asks_how(question))
    how = composer_smalltalk.hello_how(question, voice, [line, *recent], seed)
    return address.greet(" ".join(p for p in (line, how) if p), address.name_of(deps.get_config()), history)
