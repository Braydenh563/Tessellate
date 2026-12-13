"""A request to summarise a bare period, read as the question it is (L-chat-337, 479).

"summarise my week" is asked as "what did I do this week", a length wish
around it ("briefly, ...", "... in detail") kept around the recap. Carved out
of `activity` (its size cap); `activity.as_recap` still reads it.
"""

from __future__ import annotations

import re

from tessellate.ai import composer_frame, when as when_words


#: "Summarise my week", "recap last week", "sum up the month": a request for a
#: period's recap, which is asked as "what did I do ..." (the class: any
#: summary of a bare period, not of a subject). The period is read by `when`
#: (one reader, tests/test_one_reader.py); a bare unit is "this" one.
_RECAP = re.compile(
    r"^\W*(?:(?:please|pls|can you|could you|will you|would you)\s+)*(?:(?:give me|do)\s+(?:a |an |the )?)?"
    r"(?:summari[sz]e|sum up|recap|summary|rundown|overview)(?:\s+of)?\s+(?:(?:my|our|the)\s+)?(?P<span>\w.*)$",
    re.I,
)


def as_recap(text: str) -> str:
    """A request to summarise a bare period, put as the question it is: "what
    did I do this week"; any other text as it came. A length wish around it
    ("briefly, summarise my week", the "shorter" follow-on) stays said around
    the recap (L-chat-479)."""
    asked = text
    before, text, after = length_wish(text)
    found = _RECAP.match(text) if len(text) <= 200 else None
    if not found:
        return asked
    # The trailing marks are cut here, not in the pattern: a lazy span before
    # "\W*$" backtracks polynomially on a run of spaces (CodeQL).
    span = " ".join(found.group("span").split())
    end = len(span)
    while end and not (span[end - 1].isalnum() or span[end - 1] == "_"):
        end -= 1
    span = span[:end]
    #: "sum up my october": a bare month reads as "in october" (L-chat-337).
    for said in (span, f"this {span}", f"in {span}"):
        times = when_words.find(said)
        if times and times[0][2].lower() == said.lower():
            return f"{before}what did I do {said}{after}"
    return asked


_WISH_BEFORE = ("briefly, ", "briefly ", "in short, ", "quickly, ")
_WISH_AFTER = (" in detail", " in more detail", " in full", " briefly", " as bullet points", " as bullets", " as a list")


def length_wish(text: str) -> tuple[str, str, str]:
    """(wish before, the ask, wish after): string ends, never a lazy pattern (CodeQL)."""
    low = text.lower()
    before = next((w for w in _WISH_BEFORE if low.startswith(w)), "")
    core = text[len(before):].rstrip(" ?.!")
    after = next((w for w in _WISH_AFTER if core.lower().endswith(w)), "")
    return text[: len(before)], core[: len(core) - len(after)], core[len(core) - len(after):] if after else ""


def note_name(content: str) -> str:
    """A note's name as the feed says it: its title, or its first words in quotes. A one-line note with no
    title of its own is named as the note peek names it, by its first sentence, never six words that run its
    body into the name (“Uni is done!! :D Just finished…”)."""
    name = composer_frame.name_of({"content": content or ""})
    if name.startswith("“") and len([ln for ln in (content or "").splitlines() if ln.strip()]) == 1:
        return composer_frame.note_title(content) or name
    return name
