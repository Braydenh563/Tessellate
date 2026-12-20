"""Who is talking, said by the persona (L-chat-800).

Under Coach "who are you" answered "I'm Atlas" and "which persona are you" went
to note search. Atlas's voices are personas, so the app answers these from the
active persona's name and the persona list: no model, no notes. Atlas itself
(no persona, or personas off) keeps the composer's own lines.
"""

from __future__ import annotations

import re

from tessellate.ai import phrasing

_WHO = re.compile(
    r"\b(?:who\s+(?:are|r)\s+(?:you|u)|who\s+am\s+i\s+(?:talking|speaking|chatting)\s+(?:to|with)|who(?:'s|\s+is)\s+this"
    r"|tell\s+me\s+about\s+yourself|introduce\s+yourself|what(?:'s|\s+is)\s+your\s+name|what\s+are\s+you|who\s+is\s+speaking)\b",
    re.I,
)
_WHICH = re.compile(r"\b(?:which|what)\s+(?:persona|voice|character|personality)\s+(?:are|is|am)\b|\bwhich\s+(?:persona|voice)\s+is\s+this\b|\bwhat\s+persona\b", re.I)
_LIST = re.compile(
    r"\b(?:what|which)\s+(?:other\s+)?(?:personas|voices|characters|personalities)\b(?:\s+(?:are\s+there|do\s+you\s+(?:have|know)|can\s+you\s+(?:be|do)|are\s+(?:there|available)))?"
    r"|\b(?:list|show|name)\s+(?:me\s+)?(?:all\s+)?(?:the\s+|your\s+)?(?:personas|voices)\b",
    re.I,
)
_IS = re.compile(r"\bare\s+you\s+(?:an?\s+|the\s+)?([a-z][a-z' -]{1,30}?)\s*[?.!]*\s*$", re.I)
_NOT_A_NAME = frozenset("a an the ai bot robot human real person model sure ok okay there here ready busy done sorry right wrong".split())

HOW = {
    "who": (
        "I'm {t}, one of Atlas's voices. I work from your notes.",
        "This is {t}, a voice of Atlas. Ask me about your notes.",
        "{t} here, one of Atlas's voices. What do you want to look up?",
    ),
    "which": (
        "I'm {t}. You can change my voice in Settings, Personas.",
        "You are talking to {t}. Settings, Personas changes it.",
    ),
    "list": (
        "The voices are {names}. You are talking to {t}, and Settings, Personas changes it.",
        "There are {names}. This is {t}; switch in Settings, Personas.",
    ),
    "yes": ("Yes, I'm {t}.", "That is me, {t}."),
    "no": ("No, I'm {t}. Settings, Personas changes the voice.", "Not that one: I'm {t}."),
}


def kind(question: str) -> str:
    """"who", "which", "list" or "is" for an identity question, else ""."""
    q = (question or "").strip()
    if _LIST.search(q):
        return "list"
    if _WHICH.search(q):
        return "which"
    if _WHO.search(q):
        return "who"
    m = _IS.search(q)
    return "is" if m and not set(m.group(1).lower().split()) & _NOT_A_NAME else ""


def answer(question: str, title: str, personas: list[str], recent=(), seed: str = "") -> str:  # noqa: ANN001
    """The persona `title`'s answer to an identity question; "" when it is none or `title` is Atlas."""
    if not title or title.lower() == "atlas":
        return ""
    asked = kind(question)
    if not asked:
        return ""
    names = [p for p in personas if p]
    if asked == "is":
        said = (_IS.search(question).group(1) or "").lower().strip()  # type: ignore[union-attr]
        match = said in title.lower() or title.lower() in said
        if not match and said not in {p.lower() for p in names}:
            return ""
        asked = "yes" if match else "no"
    pool = HOW[asked]
    line = phrasing.choose(pool, f"persona-identity:{asked}", list(recent), seed)
    shown = ", ".join(names[:-1]) + f" and {names[-1]}" if len(names) > 1 else (names[0] if names else title)
    return line.format(t=title, names=shown)
