""""What should I read next" (L-chat-337, composer audit 1206): the first title on a reading list
that is not ticked off and that no other note says is under way or finished, with the list linked.

Pure text over the notes: a reading list is a note whose title names reading or books; its lines
are the titles. Nothing here imports the composer.
"""

from __future__ import annotations

import re

from tessellate.ai import composer_frame
from tessellate.ai.composer_study_base import Ctx, Reply
from tessellate.core.lazyre import lazy_compile

_ASK = lazy_compile(
    r"^(?:please\s+|so\s+|ok\s+)*(?:(?:what|which)(?:\s+book)?\s+(?:should|could|can|shall|do)\s+i\s+read\s+next"
    r"|what(?:'s|\s+is)\s+next\s+on\s+my\s+(?:reading|book)\s+list|what\s+to\s+read\s+next"
    r"|(?:what|which)\s+book\s+(?:is\s+)?next)\W*$",
    re.I,
)
_LIST_TITLE = lazy_compile(r"\b(?:reading\s+list|books?|to\s+read|tbr)\b", re.I)
_UNDER_WAY = lazy_compile(r"\b(?:reading|read|finished|started|halfway|loved)\b", re.I)
#: Looser than core/task_line on purpose: a reading list is ticked with a bare "[x]" or struck out.
_DONE = lazy_compile(r"^\s*(?:[-*+]\s+)?\[[xX]\]|~~")
_MARKS = lazy_compile(r"^\s*(?:[-*+]|\d+[.)])?\s*(?:\[[ xX]\]\s*)?")
_AFTER = 2


def _titles(content: str) -> list[tuple[str, bool]]:
    """Each line under a list's title, with whether it is ticked off."""
    lines = str(content or "").splitlines()[1:]
    out = []
    for line in lines:
        title = _MARKS.sub("", line).strip(" *_~")
        if title and len(title) <= 120 and not title.startswith("#"):
            out.append((title, bool(_DONE.search(line))))
    return out


def _under_way(title: str, others: list[dict]) -> bool:
    """Whether another note says the title is being read or was read ("Reading: The Overstory ...")."""
    low = title.lower()
    return any(low in str(n.get("content") or "").lower() and _UNDER_WAY.search(str(n.get("content") or "")[:200]) for n in others)


def answer(ctx: Ctx) -> Reply | None:
    if not _ASK.match(" ".join((ctx.asked or ctx.question or "").split())):
        return None
    lists = [n for n in ctx.notes if _LIST_TITLE.search(composer_frame.name_of(n)) and _titles(n.get("content"))]
    for note in lists:
        others = [n for n in ctx.notes if n is not note]
        left = [t for t, done in _titles(note.get("content")) if not done and not _under_way(t, others)]
        if left:
            name = composer_frame.name_of(note)
            text = f"Next on your [**{name}**](#/notes/{note['id']}): {left[0]}."
            if len(left) > 1:
                rest = left[1:1 + _AFTER]
                text += " After it: " + (" and ".join(rest)) + "."
            return Reply(text, cites=[{"note_id": note["id"], "sentence": left[0]}])
    return None
