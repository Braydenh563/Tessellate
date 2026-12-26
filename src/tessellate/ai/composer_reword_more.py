"""The changes to a given text that have readers of their own: spelling, person, tense, voice, tone, level and shape."""

from __future__ import annotations

import re

from tessellate.ai import composer_reword, composer_reword_person, composer_reword_shape, composer_reword_tone
from tessellate.ai.composer_request import Request

#: (what the asking says, the change); the first that fits.
_PASSES = (
    (r"\btable\b", composer_reword_shape.table),
    (r"\b(?:british|american|uk|us|australian)(?: english)? spell\w*|\b(?:british|american|uk|australian) english\b", composer_reword_person.spelling),
    (r"\b(?:first|second|third)[- ]person\b", composer_reword_person.person),
    (r"\bfuture tense\b|\bin(?:to)? the future\b", composer_reword_person.future),
    (r"\bpresent tense\b|\bin(?:to)? the present\b", composer_reword_person.present),
    (r"\bactive voice\b|\b(?:make|turn|change)\b.{0,20}\bactive\b", composer_reword_person.active),
    (r"\bpassive\b", composer_reword_person.passive),
    (r"\btweet\b|\b(?:under|within|fewer than|less than|max(?:imum)?(?: of)?) \d{2,4} (?:characters|chars)\b", composer_reword_tone.tweet),
    (r"\bparagraph\b|\binto prose\b", composer_reword_tone.paragraph),
    (r"\bchild(?:ren)?\b|\bkids?\b|\b\d{1,2}[- ]year[- ]olds?\b", composer_reword_tone.for_a_child),
    (r"\bexcit(?:ed|ement)\b|\benthusias\w+|\bthrilled\b|\bupbeat\b|\bpumped\b|\bhyped\b", composer_reword_tone.excited),
)


def answer(request: Request) -> str | None:
    if not 3 <= len(request.given) <= 20000:
        return None
    asked = composer_reword.asked_of(request)
    change = next((c for pattern, c in _PASSES if re.search(pattern, asked)), None)
    return change(request).strip() or None if change else None
