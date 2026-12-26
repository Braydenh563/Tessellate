"""Which jobs in the notes are done (L-general-8403), read for every answer: with a model and without, a job since done has
"(done)" after its sentence, and the composer never calls it still to do. `ai/one_tick.py` is what marks one done.
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import promises, promises_read
from tessellate.core import task_line
from tessellate.repo import promises as rows

_SMALL = frozenset(
    "a an the to for of on in at by with and or my me i i'll ill i'm im we our you your it its this that is are be was need needs must should have has had got will would "
    "going want wants gotta remember about promised told said today tomorrow".split()
)
#: How much of the shorter wording the other holds for the two to be one job: "Buy Lena a present" and "I still need to
#: buy a present for Lena" are, "Call Tom about the budget" and "Call Tom about the boiler" are not.
_SAME = 0.75


def job_words(text: str) -> frozenset[str]:
    found = (re.sub(r"['’]s$", "", w) for w in re.findall(r"[^\W_][\w'’]*", (text or "").lower()))
    return frozenset(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found if w not in _SMALL)


def same_job(one: str, other: str) -> bool:
    """Whether two wordings on one note name the same job."""
    a, b = job_words(one), job_words(other)
    return bool(a and b) and len(a & b) >= _SAME * min(len(a), len(b)) and (min(len(a), len(b)) > 1 or a == b)


def done_quotes(session: Session) -> dict[int, list[str]]:
    """Each note's sentences that are jobs since done, for the promises the ledger holds."""
    found: dict[int, list[str]] = {}
    for promise in promises.ledger(session).promises:
        if promise.settled_by:
            for said in promise.said:
                found.setdefault(said.entry_id, []).append(said.line.quote)
    return found


def is_done(note: dict, words: str) -> bool:
    """Whether `words` of a note (its `finished` sentences beside it) are a job since done."""
    return any(words in quote or same_job(words, quote) for quote in note.get("finished") or ())


DONE = " (done)"


class Marked:
    """What is done in the notebook, read once for a turn and asked of each note."""

    def __init__(self, session: Session) -> None:
        self._quotes = done_quotes(session)
        self._keys: dict[int, set[str]] = {}
        for (entry_id, key), (state, _at) in rows.marks(session).items():
            if state == "done":
                self._keys.setdefault(entry_id, set()).add(key)

    def quotes(self, entry_id: int, content: str) -> list[str]:
        found = list(self._quotes.get(entry_id, ()))
        if keys := self._keys.get(entry_id):
            found += [s for s in promises_read.sentences(content) if s not in found and promises.key_of(s) in keys]
        return found


def said(content: str, quotes: list[str]) -> str:
    """`content` as it is handed to an answer: "(done)" after each job that is, a ticked box excepted, which says so."""
    for quote in quotes:
        at = content.find(quote)
        if at < 0 or task_line.DONE_TASK.match(content[content.rfind("\n", 0, at) + 1 : at]):
            continue
        end = at + len(quote.rstrip(" .!"))
        content = content[:end] + DONE + content[end:]
    return content
