"""Writing acts on a note that is already there ("rewrite my sleep note more formally", "fix the
spelling in my last note", "write a note summarising my week"): they need a model as "draft an
email" does, the notes do not answer them (L-chat-500)."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

_REWRITE_ACT = lazy_compile(
    r"^(?:(?:please|can you|could you) )?(?:(?:write|make|create|draft) (?:me )?an? (?:note|entry) (?:summari[sz]ing|recapping|that summari[sz]es)\b|(?:rewrite|reword|rephrase|paraphrase|proofread|polish|shorten)\b(?=.*\b(?:notes?|entry|entries)\b)"
    r"|(?:fix|correct) (?:the |my )?(?:spelling|grammar|typos?|wording|punctuation)\b"
    #: A table drawn from a note is written, so it needs a model too (L-chat-500).
    r"|(?:make|create|build|draw|draft) (?:me )?(?:a |an )?table (?:of|from|out of|for)\b|(?:turn|make|convert) .+? into (?:a |an )?table\b)",
    re.I,
)


def matches(text: str) -> bool:
    return bool(_REWRITE_ACT.match(text))
