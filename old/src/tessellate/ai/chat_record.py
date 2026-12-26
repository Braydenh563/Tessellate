"""A document or map made from a chat ("Save this chat as a document", "Make a mind map of this chat").

It holds the question and Atlas's last answer, under the question as its title, so asking again read it
first and quoted the chat back in place of the note the answer came from (audit 1222 A1). Told by its shape,
not a mark, so one saved before this is known too: a "You:" line and then another speaker's.
"""

from __future__ import annotations

import re
from collections.abc import Callable

_YOU = re.compile(r"^[^\w\n#]*You:[*_]*[ \t]", re.M)
_SPEAKER = re.compile(r"^[^\w\n#]*(?!You:)[^\n:*]{1,60}:[*_]*[ \t]", re.M)
#: Words that ask for the thing itself: "what is on my Harbor launch map".
_ASKED_FOR = re.compile(r"\b(?:(?:white)?boards?|mind ?maps?|maps?|documents?|docs?|chats?|conversations?|transcripts?)\b", re.I)


def holds_a_chat(text: str) -> bool:
    """Whether a text reads as a saved chat: a "You:" line, then a line of the one who answered."""
    you = _YOU.search(text or "")
    return bool(you and _SPEAKER.search(text, you.end()))


def notes_over_chats(question: str, rows: list[dict], notes: list[dict], holds: Callable[[str], bool]) -> list[dict]:
    """`rows` without the ones made from a chat where a note or another row holds the words too.

    With nothing else to read they stay, last: the chat may be the only place a fact was written."""
    if _ASKED_FOR.search(question or ""):
        return rows
    made = [row for row in rows if holds_a_chat(str(row.get("content") or ""))]
    if not made:
        return rows
    own = [row for row in rows if row not in made]
    return own if any(holds(str(row.get("content") or "")) for row in own + notes) else own + made
