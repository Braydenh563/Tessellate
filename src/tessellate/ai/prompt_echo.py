"""A reply that reads out its own instructions, with those sentences taken off (L-chat-8440).

A model under 1B answers "what should I do today?" with "The current date and time on the app is
2026-12-27T03:03:00+00:00 (UTC)" and "what is my notebook about?" with "You're a librarian and you've been asked to"
(Qwen2.5 0.5B, measured 2026-12-27). None of it is for the reader. A sentence goes when it says seven words in a row
that the app's own briefs say, or holds the prompt's clock. The persona, the profile, the notes and the worked facts
are no brief: saying those back is an answer.
"""

from __future__ import annotations

import re
from functools import lru_cache

from tessellate.core.lazyre import lazy_compile

#: Said when nothing is left and the app has no answer of its own to put there.
ONLY_ECHO = "The model repeated its instructions instead of answering. Ask it again, or pick a larger model in [Settings](#/settings/models)."

_RUN = 7
_WORD = re.compile(r"[a-z0-9']+")
#: The clock the prompt ends with, and the part the model was given told back in the second person.
_CLOCK = lazy_compile(
    r"\b20\d\d-\d\d-\d\dT\d\d:\d\d|\bcurrent date and time\b|\bthe next seven days are (?:mon|tue|wed|thu|fri|sat|sun)"
    r"|\byou(?:'re| are) (?:(?:a|the|atlas),? )*librarian\b",
    re.IGNORECASE,
)
#: Asked what the clock says, a reply may say it.
_ASKS_CLOCK = lazy_compile(r"\b(?:date|time|clock|days?)\b", re.IGNORECASE)
#: Sentences and lines, each with the space after it, so what is kept is kept as written.
_PIECE = re.compile(r"[^\n]*?(?:[.!?][)\]\"'\u201d\u2019*]*(?=\s|$)[ \t]*|\n+|$)")


def _runs(text: str) -> set[tuple[str, ...]]:
    words = _WORD.findall(text.lower().replace("\u2019", "'"))
    return {tuple(words[i : i + _RUN]) for i in range(len(words) - _RUN + 1)}


@lru_cache(maxsize=1)
def _briefs() -> frozenset[tuple[str, ...]]:
    """Every run of seven words in what the app tells a model and no person wrote."""
    from tessellate.ai import drafting, librarian, presets

    said = [
        librarian.GROUNDING, librarian.ASK_OVERVIEW, librarian.CONVERSATIONAL, librarian.ABOUT_APP_BRIEF,
        librarian.GENERAL_BRIEF, librarian.MAYBE_OWN_BRIEF, librarian.FACTS_BRIEF, librarian.FACTS_WORKED_BRIEF,
        librarian.FACTS_DRAFT_BRIEF, librarian.BRIEF_HEADER, librarian.CITE_HEADER, drafting.DRAFTING,
        *librarian.STYLE_HINTS.values(), *librarian.STYLE_HINTS_NO_NOTES.values(), *(librarian.length_hint(m) for m in presets.MODES),
    ]
    return frozenset(run for text in said for run in _runs(text))


def without(text: str, question: str = "") -> str:
    """`text` less each sentence that is the prompt's and not the model's; "" when that was all of it. A run of words the
    question itself says is no echo of the brief."""
    if not text.strip():
        return text
    briefs = _briefs() - _runs(question)
    clock_asked = bool(_ASKS_CLOCK.search(question))

    def recited(piece: str) -> bool:
        return bool(_runs(piece) & briefs) or bool(_CLOCK.search(piece)) and not clock_asked

    pieces = _PIECE.findall(text)
    if not any(recited(piece) for piece in pieces):
        return text
    return re.sub(r"\n{3,}", "\n\n", "".join(p for p in pieces if not recited(p))).strip()
