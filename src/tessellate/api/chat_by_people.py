"""A day or a price that stands in a note joined to the thing asked about only by its people.

"When does Harlow launch": the note headed Harlow says Priya and Sam are on it, and "Met Priya and Sam. Launch is
26 January" never says Harlow. So the Harlow note is shown first, as giving no day, and the other is mentioned as
another: the two are joined by who is in them and nothing else. It is read by rule, so it is the same with a model or without.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import cite_marks, grounding, moved_on, realise, study
from tessellate.api import chat_moved
from tessellate.core.calendar_words import day_said

_KINDS = (moved_on.DATE, moved_on.AMOUNT)
#: One person in both is no join: Priya is in the dentist's note too.
_SHARED = 2
_SHOWN = 3


def _stems(text: str) -> frozenset[str]:
    return frozenset(study.content_stems(text))


def _headed(note: moved_on.Note) -> frozenset[str]:
    """What a note is headed, as words; none of a note that opens on a sentence."""
    first = note.content.lstrip("# \n").split("\n", 1)[0]
    return _stems(first) - moved_on.SAYS_NO_MORE if len(first.split()) <= 4 and "\n" in note.content.strip() else frozenset()


def _facts(note: moved_on.Note, kinds: tuple[str, ...], asked: frozenset[str]) -> list[moved_on.Fact]:
    #: The clause that holds the value, not the line: "launch is 26 January, slides by the 20th" has one launch day.
    return [f for f in moved_on.read(note) if f.kind in kinds and asked <= _stems(f.clause)]


def _all(book: moved_on._Book) -> list[moved_on.Note]:
    return [row.note for row in book.rows.values() if row.note]


#: A note's own words for what it is about: "about the newsletter", "for our site", "newsletter: ...".
_TOPIC = re.compile(r"(?:\b(?:about|regarding|re|discuss(?:ed|ing)?)\s+(?:(?:the|a|an|our|their|my)\s+)?|\b(?:for|on)\s+(?:the|a|an|our|their|my)\s+)([^\W\d_]{3,})", re.I)
_LABEL = re.compile(r"(?:^|[.!?]\s+)([^\W\d_][\w' -]{2,30}):", re.M)
#: Words that can stand before or after the thing asked without saying whose it is.
_PLAIN = frozenset(
    "the a an our their my its his her this that these those new next final planned revised official big public soft is are was be on in at to by of for and or "
    "has will would should moved pushed set now still first same date day time week month year it them us me you him".split()
)


def _other_topic(note: moved_on.Note, ours: frozenset[str], of_it: frozenset[str]) -> bool:
    """Whether the note says it is about something else, however it is written: "about the newsletter", "the newsletter
    launch", "launch of the newsletter", "newsletter: ...", or a heading of its own."""
    named = [*_TOPIC.findall(note.content), *_LABEL.findall(note.content)]
    words = re.findall(r"[^\W\d_]+|[.!?:;,\n]", note.content.lower())
    for i, word in enumerate(words):
        if _stems(word) and _stems(word) <= of_it:
            if i and words[i - 1][0].isalpha():
                named.append(words[i - 1])
            if words[i + 1 : i + 2] in (["of"], ["for"]):
                named += [w for w in words[i + 2 : i + 4] if w not in _PLAIN][:1]
    named += [" ".join(sorted(_headed(note)))]
    return any((stems := _stems(n) - moved_on.SAYS_NO_MORE) and not stems & ours and not set(n.lower().split()) <= _PLAIN for n in named)


def _others(book: moved_on._Book, home: moved_on.Note, people: frozenset[str], of_it: frozenset[str]) -> frozenset[str]:
    """What the notes headed something else are called, where the same people are on that too and it says what is asked."""
    return frozenset(w for n in _all(book) if n.id != home.id and of_it <= _stems(n.content) and len(people & book.names(n)) >= _SHARED for w in _headed(n))


def _joined(book: moved_on._Book, home: moved_on.Note, kinds: tuple[str, ...], of_it: frozenset[str]) -> tuple[frozenset[str], list[moved_on.Fact]]:
    """The people on it, and what the notes that name two of them say of what is asked, the newest first."""
    people = frozenset(p for p in book.names(home) if not _stems(p) & _headed(home))
    if len(people) < _SHARED or _others(book, home, people, of_it):
        return people, []
    #: The thing, what is asked of it, and who is on it: none of these is another topic.
    ours = _headed(home) | of_it | _stems(" ".join(people))
    found = [
        f for n in _all(book) if n.id != home.id and len(people & book.names(n)) >= _SHARED and not _other_topic(n, ours, of_it)
        #: "Orchid launch is 26 January" is Orchid's, whoever was in the room.
        for f in _facts(n, kinds, of_it) if not {w for w in moved_on.capitals(f.said)[0]} & (book.names(n) - people)]
    return people, sorted(found, key=lambda f: f.at, reverse=True)


def _held(note: moved_on.Note) -> dict:
    return {"id": note.id, "content": note.content}


def _line(fact: moved_on.Fact, today: date) -> str:
    value = f"{fact.value:%A} {day_said(fact.value.date(), today)}" if fact.kind == moved_on.DATE else fact.phrase
    return f"{value}: {cite_marks.quoted(_held(fact.note), fact.quoted, fact.at.date(), today)}"


def _on_it(people: frozenset[str], fact: moved_on.Fact, book: moved_on._Book) -> str:
    return realise.join_items(sorted(p.capitalize() for p in people & book.names(fact.note)))


def _found(session: Session, book: moved_on._Book, home, kinds, asked) -> tuple[frozenset[str], list[moved_on.Fact]]:  # noqa: ANN001
    """What the notes of its people say, each value once; nothing when a note that names the thing says it."""
    name = _headed(home)
    if any(_facts(n, kinds, asked) for n in _all(book) if name <= _stems(n.content)):
        return frozenset(), []
    people, facts = _joined(book, home, kinds, asked)
    stale = {(c.was.note.id, c.was.place) for c in moved_on.ledger(session).changes}
    return people, list({f.value: f for f in reversed(facts) if (f.note.id, f.place) not in stale}.values())[::-1][:_SHOWN]


def _worded(home, people, facts: list, kind, book, now: datetime) -> tuple[str, list[dict]]:
    what = "date" if kind == moved_on.DATE else "price"
    #: Never led with: nothing ties the other note's value to this thing but who is in both.
    own = f"{realise.opening(cite_marks.named(_held(home), home.at.date(), now.date()))} gives no {what} for it."
    one = len(facts) == 1
    said = f"Another note has {_line(facts[0], now.date())}." if one else "Other notes have:\n\n" + "\n".join(f"- {_line(f, now.date())}" for f in facts)
    which = "That one does not name it, but it has" if one else "None of these names it, but they have"
    rows = [{"note_id": home.id, "sentence": home.content.split("\n", 1)[0]}, *({"note_id": f.note.id, "sentence": f.quoted} for f in facts)]
    return f"{own}\n\n{said}{' ' if one else chr(10) * 2}{which} {_on_it(people, facts[0], book)} in common with it.", rows


def told(session: Session, question: str, now: datetime) -> tuple[str, list[dict]]:
    """The thing's own note, which gives no day or price, then what another note of its people has, and that only the
    people join them; "" when a note that names the thing says it itself. The rows are what the answer is read off."""
    kinds, asked = chat_moved.asked_for(question)
    kinds = tuple(k for k in kinds if k in _KINDS)
    if len(kinds) != 1 or len(asked) < 2:
        return "", []
    book = moved_on.book(session)
    home = next((n for n in sorted(_all(book), key=lambda n: n.at, reverse=True) if (head := _headed(n)) and head < asked), None)
    if home is None:
        return "", []
    people, facts = _found(session, book, home, kinds, asked - _headed(home))
    if not facts:
        return "", []
    return _worded(home, people, facts, kinds[0], book, now)


def answer(session: Session, question: str, now: datetime) -> str:
    return told(session, question, now)[0]


def events(session: Session, question: str, now: datetime) -> list[dict] | None:
    said, rows = told(session, question, now)
    return [{"type": "answer", "delta": said}, grounding.listed_event(rows)] if said else None
