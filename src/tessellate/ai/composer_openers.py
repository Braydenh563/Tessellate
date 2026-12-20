"""Discourse openers and corrections, read before any reader sees the question.

"ok, by the way when is the accounting exam" asks the exam question; "actually
never mind" is "never mind"; "no, I meant the golf one" asks the turn before
again about the golf note; "back to the trip, who's going?" keeps the trip in
the question. Without this each opener was searched as if it were a topic
(L-chat-737)."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: Words that are also notes' words ("well being", "right of way") open a question only with a comma, or after a plain opener.
_OPENER = lazy_compile(
    r"^\s*(?:(?:ok(?:ay)?|anyway|anyways|actually|alright)[,.!]?\s+|(?:so|well|oh|hmm|right),\s+|by the way[,.]?\s+|btw[,.]?\s+|one more thing[,.:]?\s+)+(?:so\s+)?(?P<rest>\S.*)$",
    re.I,
)
_BACK_TO = lazy_compile(r"^\s*back to (?P<x>[^,]+?),\s*(?P<q>\S.*)$", re.I)
_MEANT = lazy_compile(
    r"^\s*(?:no|nope|not that(?: one)?|wrong one)[,.!]?\s+(?:i meant\s+|i mean\s+)?(?:the one about\s+|the one with\s+)?(?P<x>\S.*)$"
    r"|^\s*(?:i meant|i mean)\s+(?P<x2>\S.*)$",
    re.I,
)
_SHOW = lazy_compile(r"^\s*(?P<verb>show me|show|open|find|read|pull up|get)\s+", re.I)
_BARE = lazy_compile(r"^\s*(?:never mind|nevermind|nvm|forget it|cancel)[\s.!]*$", re.I)


def _subject(said: str) -> str:
    said = said.strip(" \t.?!")
    said = re.sub(r"^(?:the|my|that|this)\s+", "", said, flags=re.I)
    return re.sub(r"\s(?:one|note|entry)$", "", said, flags=re.I).strip()


def reword(question: str, history: list[dict]) -> str:
    """The question with its discourse opener taken off, or a correction turned
    into the turn before asked about the corrected subject; unchanged when it is
    neither."""
    opened = _OPENER.match(question)
    text = opened.group("rest") if opened else question
    back = _BACK_TO.match(text)
    if back:
        return f"{back.group('q').rstrip()} {back.group('x').strip()}".strip()
    previous = str(history[-1].get("question") or "") if history else ""
    meant = _MEANT.match(text)
    if meant and previous and not _BARE.match(text):
        subject = _subject(meant.group("x") or meant.group("x2") or "")
        if subject and _SHOW.match(previous):
            return f"{_SHOW.match(previous).group('verb')} the {subject} note"
    return text if opened else question
