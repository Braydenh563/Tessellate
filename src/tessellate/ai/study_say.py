"""Study requests said another way, restated in the words the quiz and flashcard reader knows (L-chat-391).

"Make flashcards from my stats tag" and "make a quiz from the Kyoto ideas note" mean what "make flashcards from my
stats notes" and "quiz me on the Kyoto ideas note" mean. The composer's study reader is left as it is: the
sentence is restated before it reads, and what was typed is kept (`raw_question`).
"""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_LEAD = r"^(?P<lead>(?:(?:please|pls|can you|could you|would you)\s+)*)"
_TAG = lazy_compile(rf"{_LEAD}(?P<verb>make|create|build|generate)\s+(?:me\s+)?(?P<what>flash\s?cards?|a quiz|quiz)\s+(?:from|on|of|about|for)\s+(?:the |my )?(?:#)?(?P<t>[\w-]+)\s+tag$", re.I)
_QUIZ_NOTE = lazy_compile(rf"{_LEAD}(?:make|create|build|generate)\s+(?:me\s+)?(?:a |the )?quiz\s+(?:from|on|of|about|for)\s+(?P<n>.+?\bnote)$", re.I)
_CARDS_NOTE = lazy_compile(rf"{_LEAD}(?:make|create|build|generate)\s+(?:me\s+)?(?:some\s+)?flash\s?cards?\s+(?:from|on|of|about|for)\s+(?P<n>.+?\bnote)$", re.I)


def restate(question: str) -> str:
    """`question` in the words the study reader knows, or unchanged."""
    said = " ".join(question.split())
    if found := _TAG.match(said):
        what = found.group("what").lower()
        cards = what.startswith("flash")
        return f"make flashcards from my {found.group('t')} notes" if cards else f"quiz me on my {found.group('t')} notes"
    if found := _QUIZ_NOTE.match(said):
        return f"quiz me on {found.group('n')}"
    if found := _CARDS_NOTE.match(said):
        return f"make flashcards from {found.group('n')}"
    return question
