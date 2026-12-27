"""The words of an answer about the person, let through as they come and held at the first thing nothing read holds.

An answer is checked when it is whole (`own_facts`), which was too late for the page: "Your next boiler service is on 14
September" stood on it while the model wrote on, and stayed, and was saved, when Stop was pressed (2026-12-26). So a figure
or a name that was not read waits, with all after it, for the check: it then comes with its mark, or never."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from datetime import datetime

from tessellate.ai import figure_match, own_facts
from tessellate.core.sentence_end import SENTENCE_GAP

#: What comes while an answer is written and ends no part of it.
_BESIDE = frozenset({"thinking", "stats"})
#: Past this many characters no word to come makes a held figure another one ("5" and then "January").
_SETTLED = 60


class _Words:
    def __init__(self, question: str, now: datetime):
        self.question, self.now = question, now
        self.text, self.sent, self.settled = "", 0, False
        self.read: list[figure_match.Read] = []
        self.against: own_facts.Against | None = None

    def take(self, delta: str, read: list[figure_match.Read] | None) -> str:
        """The words that may be shown now that `delta` has come."""
        self.text += delta
        if read is None:
            return self.rest()
        if self.settled:
            return ""
        if self.against is None or len(read) != len(self.read):
            self.read, self.against = read, own_facts.against(self.question, read, self.now)
        #: A word still being written may be half a figure: "£30" of "£30,000".
        end = max(self.text.rfind(" "), self.text.rfind("\n")) + 1
        return self._release(self._first_unread(end)) if end > self.sent else ""

    def rest(self) -> str:
        """All that is held, the check having let it stand."""
        self.settled = False
        return self._release(len(self.text))

    def drop(self) -> None:
        self.text, self.sent, self.settled = "", 0, False

    def _release(self, upto: int) -> str:
        said, self.sent = self.text[self.sent : upto], max(self.sent, upto)
        return said

    def _first_unread(self, end: int) -> int:
        """Where the first claim that is not backed begins, or `end`."""
        start = max((m.end() for m in SENTENCE_GAP.finditer(self.text, 0, self.sent)), default=0)
        tail = self.text[start:end]
        if own_facts.is_an_honest_no(self.text):
            return end
        unread = [c.said for c in self.against.claims(tail) if not c.backed]
        if not unread:
            return end
        at = min(max(tail.find(said, self.sent - start), 0) + start for said in unread)
        self.settled = end - at > _SETTLED
        return max(at, self.sent)


def held_until_checked(
    events: Iterable[dict], question: str, read: Callable[[], list[figure_match.Read] | None], now: datetime
) -> Iterator[dict]:
    """A turn's events, its answer's words held as above. `read` gives what was read so far; None when nothing is checked."""
    if not own_facts.is_asked_for(question):
        yield from events
        return
    words = _Words(question, now)
    for event in events:
        kind = event.get("type")
        if kind == "answer" and event.keys() == {"type", "delta"}:
            if said := words.take(event["delta"], read()):
                yield {"type": "answer", "delta": said}
            continue
        if kind == "answer_final":
            words.drop()
        elif kind not in _BESIDE and (said := words.rest()):
            yield {"type": "answer", "delta": said}
        yield event
    if said := words.rest():
        yield {"type": "answer", "delta": said}
