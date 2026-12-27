"""Promises across the notebook: what the person owes people, and what people owe them, with no model.

`ai/promises_read.py` reads one note's sentences. This module puts the notes in the order they were written and
follows each promise through them:

- the same thing for the same person again is **the same promise, raised again**, not a second one: "I told Lena I'd
  send her two case studies", then "Asked for the case studies again";
- a later sentence that says it happened **settles** it, and is kept as the evidence: "Sent Priya the scope";
- one nobody has mentioned for `QUIET_DAYS` has **gone quiet**: off the list that asks for attention, and still there;
- the person has the last word. A hand mark (`repo/promises.py`) settles one, sets it aside or opens it again, and a
  note written after the mark can still raise it.

**Nothing is stored but the marks.** The ledger is worked out from the notes each time, so an edited note, a binned
one or one turned private changes it at once, and no copy of a private sentence is left behind. Reading a note costs
up to a millisecond and is remembered by its text and the known names it could hold (`_READ`), so only a changed note,
or one that names somebody new, is read twice. The first reading after a start is `ai/warm_reads.py`'s.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from tessellate.ai import address, promises_deeds, promises_owned
from tessellate.ai import promises_read as read
from tessellate.ai.promises_read import MINE, MONEY, THEIRS, Line, guess_key, key_of, who_key
from tessellate.ai.study import note_title
from tessellate.core import clock, config, text_memo
from tessellate.core.listing import listed
from tessellate.entry import people_names
from tessellate.repo import promises as rows

if TYPE_CHECKING:
    from tessellate.core.afterunlock import Turns

STATES = ("open", "quiet", "settled", "dropped")
#: A promise nobody has mentioned for this long, with no day still ahead of it, has gone quiet.
QUIET_DAYS = 60
#: What a guess can be marked, and how many marked make a count worth saying: from two or three nothing is told.
OUTCOMES = ("right", "wrong", "partly")
#: The app's own mark, not an answer: the person has seen the question, which stands for that day and is not put again.
ASKED = "asked"
#: The person says this sentence is a guess, and it waits for its day; or that one marked so is none after all, which is
#: kept apart from "dropped", a word a promise's sentence can hold too.
GUESS, NOT_ONE = "guess", "not"
#: What the person can have said of a guess's sentence, each of which makes it one whatever the reader sees in it.
_HELD = frozenset({*OUTCOMES, ASKED, GUESS, NOT_ONE})
#: Neither is an answer.
_WAITING = frozenset({ASKED, GUESS})
#: How many of the guesses still ahead of their day are listed, nearest first.
LATER = 50
SCORE_FROM = 5
#: A day this close puts a promise near the top.
SOON_DAYS = 7
#: Notes whose reading is remembered: past it the oldest is read again when it is wanted.
_REMEMBER = 20_000
_READ = text_memo.Rows(_REMEMBER)
#: The last few ledgers, by everything they were worked out from (`rows.seen`): a space each, and a reminder's.
_KEEP = 4
_LEDGERS = text_memo.Rows(_KEEP)

#: What somebody does to get their own thing back: "Dan picked up the drill" settles "Give back the drill".
_TOOK = frozenset({"collected", "picked up"})
#: The marks `promises_read` takes out of a line before it looks for names, and a word as a name begins with one.
_MARKS = re.compile(r"[*_`\[\]]")
_WORD = re.compile(r"[^\W_]+")


#: A link or a picture, and a link to a note, as they are written: what is read of each is its words.
#: No "[" in what is shown and one pair of brackets in an address: each start is read once, however many there are.
_LINKED = re.compile(r"!?\[(?P<shown>[^\[\]\n]*)\]\((?:[^()\n]|\([^()\n]*\))*\)")
_WIKI = re.compile(r"\[\[(?:[^\[\]|\n]*\|)?(?P<shown>[^\[\]\n]*)\]\]")


@dataclass(frozen=True)
class Said:
    """One sentence about a promise, and the note it is in."""

    entry_id: int
    at: datetime
    line: Line

    @property
    def key(self) -> str:
        return guess_key(self.line.quote) if self.line.kind == "guesses" else key_of(self.line.quote)


@dataclass
class Promise:
    side: str
    person: str
    said: list[Said] = field(default_factory=list)
    settled_by: str = ""  # "note", "tick" or "you"
    evidence: Said | None = None
    settled_at: datetime | None = None
    dropped: bool = False
    mark: str | None = None
    n: int = 0  # its place in the order they were made
    others: list[str] = field(default_factory=list)  # who else it is with: "Nell and Rowan"
    paid: float = 0.0  # what has come back of a sum, while some is still owed
    repaid: list[Said] = field(default_factory=list)  # every sentence that says some of it came back
    part_done: dict[str, Said] = field(default_factory=dict)  # whose part a note says is done

    @property
    def everyone(self) -> list[str]:
        return [self.person, *self.others]

    @property
    def owing(self) -> list[str]:
        """Who it is still with: all of them, less those whose part is done. Closed, it is everyone's again."""
        left = [key for key in self.everyone if key not in self.part_done]
        return left if left and not self.settled_by else self.everyone

    @property
    def id(self) -> str:
        return f"{self.said[0].entry_id}-{self.said[0].key}"

    @property
    def what(self) -> str:
        """The first way it was put that says what it is: "Reply" gives way to "Approve the second invoice"."""
        makes = [s.line for s in self.said if s.line.kind == "makes"]
        return next((line.what for line in makes if line.words), makes[0].what)

    @property
    def money(self) -> tuple[str, float] | None:
        """The currency and the sum, of a thing that is money."""
        hit = re.search(MONEY, self.what)
        return (hit.group(0)[0], sum_of(hit.group(0))) if hit else None

    @property
    def told(self) -> str:
        """`what`, and how much of it has come back."""
        if not self.paid or self.closed:
            return self.what
        mark, whole = self.money
        return f"{self.what} ({money_said(mark, self.paid)} paid back, {money_said(mark, whole - self.paid)} left)"

    @property
    def deeds(self) -> set[str]:
        """The verbs it was promised with, "" for a thing owed that names none."""
        return {s.line.deed for s in self.said if s.line.kind == "makes"}

    @property
    def closed(self) -> bool:
        return bool(self.settled_by) or self.dropped

    @property
    def last(self) -> datetime:
        return self.said[-1].at

    @property
    def due(self) -> date | None:
        """The newest day anybody named for it."""
        return next((s.line.due for s in reversed(self.said) if s.line.due), None)

    @property
    def guess(self) -> bool:
        """Whether `due` was read from the kind of thing it is ("a christmas present"), not from a day named."""
        return next((s.line.guess for s in reversed(self.said) if s.line.due), False)

    @property
    def notes(self) -> int:
        return len({s.entry_id for s in self.said})

    def state(self, today: date) -> str:
        if self.dropped:
            return "dropped"
        if self.settled_by:
            return "settled"
        due = self.due
        gone = (today - self.last.date()).days > QUIET_DAYS and (due is None or due < today - timedelta(days=QUIET_DAYS))
        return "quiet" if gone else "open"


# -- who is who ----------------------------------------------------------------


class _People:
    """One key per person. "Priya" is Priya Nair when hers is the only full name that starts so."""

    def __init__(self, names: Iterable[str], same: dict[str, str] | None = None) -> None:
        #: Each other name's key and the person's own, and how that person's name is written.
        self.same = {who_key(other): who_key(name) for other, name in (same or {}).items()}
        self._main = {who_key(name): name for name in (same or {}).values()}
        self.known = {who_key(name) for name in names}
        self.known |= {key.split()[0] for key in self.known if " " in key}
        self._full: dict[str, set[str]] = {}
        self._spelt: dict[str, Counter[str]] = {}
        for key in self.known:
            self._add(key)

    def _add(self, key: str) -> None:
        if " " in key:
            self._full.setdefault(key.split()[0], set()).add(key)

    def meet(self, line: Line) -> None:
        for name in (*line.people, *line.names):
            self._add(who_key(name))

    def key(self, name: str) -> str:
        key = self.same.get(who_key(name), who_key(name))
        full = self._full.get(key, set())
        return next(iter(full)) if len(full) == 1 else key

    def spell(self, name: str) -> str:
        """The person's key, and a count of this spelling of them."""
        key = self.key(name)
        self._spelt.setdefault(key, Counter())[name] += 1
        return key

    def name(self, key: str) -> str:
        """As the notes most often write them; somebody with other names, by their own."""
        if key in self._main:
            return self._main[key]
        spelt = self._spelt.get(key)
        name = spelt.most_common(1)[0][0] if spelt else key.title()
        return name[0].upper() + name[1:]

    def called(self, key: str) -> list[str]:
        """Every name a person's key is said by, a first name too when nobody else has it."""
        first = key.split(" ")[0]
        alone = [first] if self._full.get(first) == {key} and not people_names.is_ordinary(first) else []
        return [self.name(key), *alone, *(other for other, own in self.same.items() if own == key)]


# -- what is remembered of a note ----------------------------------------------


@text_memo.lru(8)
def _by_first_word(known: frozenset[str]) -> tuple[frozenset[str], dict[str, list[str]]]:
    """The known names by the word each begins with, and the set itself: the same object for every equal set, so
    a thousand notes are held against it without comparing it name by name."""
    found: dict[str, list[str]] = {}
    for name in known:
        if first := _WORD.search(name):
            found.setdefault(first.group(0), []).append(name)
    return known, found


def _named_here(content: str, by_first_word: dict[str, list[str]]) -> frozenset[str]:
    """The known names a note could hold. Nothing else in `known` can change how it reads, so somebody new to the
    notebook has only the notes that could name them read again, not every one."""
    words = _WORD.findall(_MARKS.sub("", content).casefold().replace("mom", "mum"))
    return frozenset(name for first in by_first_word.keys() & set(words) for name in by_first_word[first])


class _Notes:
    """What notes say, from memory while a note's words, its days, what the person said are guesses in it and the known
    names it could hold are the same."""

    def __init__(self, zone, known: frozenset[str], marks: dict[tuple[int, str], tuple[str, datetime]]) -> None:
        self._zone = zone
        self._known, self._by_first_word = _by_first_word(known)
        self._held: dict[int, set[str]] = {}
        for (entry_id, key), (state, _) in marks.items():
            if state in _HELD:
                self._held.setdefault(entry_id, set()).add(key)

    def read(self, session: Session, notes: list, turns: Turns | None = None) -> dict[int, tuple[list[Line], datetime]]:
        """The lines of each note with words in it, and when it was written, by note."""
        found, late = {}, {}
        for note in notes:
            if not note.content:
                continue
            written = note.created_at.astimezone(self._zone)
            edited = self._edited(note, written)
            held = frozenset(self._held.get(note.id, ()))
            key = (hashlib.sha1(note.content.encode(), usedforsecurity=False).digest(), written.date(), edited, held)
            lines = self._recall(key, note.content)
            if lines is None:
                lines = promises_owned.over(read.read_note(note.content, written, self._known, (), held), note.content, written)
                if lines and edited:
                    late[note.id] = note.content, key
                else:
                    self._keep(key, note.content, lines)
            found[note.id] = lines, written
            if turns is not None:
                turns.rest()
        #: Only a note with something in it, edited on a later day, has its history opened.
        before = rows.versions(session, list(late)) if late else {}
        for entry_id, (content, key) in late.items():
            lines, written = found[entry_id]
            if entry_id in before:
                here = [(text, until.astimezone(self._zone)) for text, until in before[entry_id]]
                lines = promises_owned.over(read.read_note(content, written, self._known, here, key[-1]), content, written)
                found[entry_id] = lines, written
            self._keep(key, content, lines)
        return found

    def _edited(self, note, written: datetime) -> datetime | None:
        """When the note was last edited. None for an edit on the day it was written, which changes no date."""
        edited = note.edited_at and note.edited_at.astimezone(self._zone)
        return edited if edited and edited.date() > written.date() else None

    def _recall(self, key: tuple, content: str) -> list[Line] | None:
        asked, readings = _READ.get(key) or (None, {})
        if asked is self._known:
            return readings[None]
        lines = readings.get(_named_here(content, self._by_first_word)) if readings else None
        return None if lines is None else self._keep(key, content, lines)

    def _keep(self, key: tuple, content: str, lines: list[Line]) -> list[Line]:
        _asked, readings = _READ.get(key) or (None, {})
        _READ.put(key, (self._known, {**readings, _named_here(content, self._by_first_word): lines, None: lines}))
        return lines


# -- the replay ----------------------------------------------------------------


#: What settles a thing owed that names no verb: "I'll pay Tom back" is about "I owe Tom 20".
_PAYS = frozenset({"pay", "back", "hand", "done"})


def sum_of(money: str) -> float:
    return float(money[1:].strip().replace(",", ""))


def money_said(mark: str, amount: float) -> str:
    return f"{mark}{amount:,.0f}" if amount == int(amount) else f"{mark}{amount:,.2f}"


def alike(a: frozenset[str], b: frozenset[str]) -> bool:
    """Whether two sets of words are about one thing: two thirds of the shorter one, and all of a short one. "The
    launch dates" is not "the launch email"."""
    small = min(len(a), len(b))
    return small > 0 and len(a & b) * 3 >= small * 2


def _amounts(words: frozenset[str]) -> set[str]:
    return {word for word in words if word.isdigit()}


def _matches(promise: Promise, line: Line) -> bool:
    if line.words:
        return any(alike(s.line.words, line.words) and _one_amount(s.line, line) for s in promise.said)
    #: "Still waiting on Tom" is about whatever he already owes; "I'll call Tom" only about a call.
    return line.kind != "makes" or not line.deed or _same_deed(promise, line)


def _one_amount(a: Line, b: Line) -> bool:
    """"Owe Sam 20 for the tickets" and "owe Sam 45 for the tickets" are two debts."""
    one, other = _amounts(a.words), _amounts(b.words)
    return not one or not other or bool(one & other)


def _same_deed(promise: Promise, line: Line) -> bool:
    """Whether a promise that names only its verb is this one: the same kind of deed, or paying what is owed."""
    kind = promises_deeds.kind(line.deed)
    if any(promises_deeds.kind(deed) == kind if deed else kind in _PAYS for deed in promise.deeds):
        return True
    return any(s.line.words and s.line.words <= read.words_of(line.deed) for s in promise.said)


def _about(promise: Promise, line: Line) -> bool:
    """Whether what a sentence says happened, or one part of it, is the thing promised."""
    makes = [s.line.words for s in promise.said if s.line.words]
    return any(alike(words, part) for words in makes for part in (line.words, *line.parts))


def _done(promise: Promise, line: Line) -> bool:
    """Whether the deed is the one promised: "Read Priya's scope" is not sending her one."""
    return any(promises_deeds.settles(line.deed, deed) for deed in promise.deeds)


def _taken_back(promise: Promise, line: Line) -> bool:
    """"Dan picked up the drill" is his doing, and what you owed him."""
    return bool(line.who) and promise.side == MINE and line.what in _TOOK and promise.what.startswith("Give back")


def _kept(promise: Promise, line: Line, persons: list[str], people: _People) -> bool:
    """Whether a sentence that says something happened settles this promise."""
    if persons and not set(persons) & set(promise.owing):
        return False
    about = _about(promise, line)
    if line.side and line.side != promise.side:
        return about and _taken_back(promise, line)
    if not _done(promise, line):
        return False
    if persons:
        return about or _named_by_the_deed(promise, line)
    if set(promise.owing) & {people.key(name) for name in line.people}:
        return about
    #: Nobody is named at all: every word of the promise has to be there, and more than one of them.
    return any(len(s.line.words) > 1 and s.line.words <= line.words for s in promise.said if s.line.words)


def _named_by_the_deed(promise: Promise, line: Line) -> bool:
    """"Called Mum" settles "Call Mum", which has no thing in it to match on, and "I owe Mum a call"."""
    if line.words:
        return False
    makes = [s.line.words for s in promise.said if s.line.words]
    return not makes or any(words <= read.words_of(line.deed) for words in makes)


class _Live:
    """The open promises while the notes are replayed, found by their person and by their words: a notebook of
    thousands holds each sentence against the few it could be about, not against all of them."""

    def __init__(self) -> None:
        self._with: dict[tuple[str, str], dict[int, Promise]] = {}
        self._words: dict[str, dict[int, Promise]] = {}

    def add(self, promise: Promise, line: Line) -> None:
        for person in promise.owing:
            self._with.setdefault((promise.side, person), {})[promise.n] = promise
        for word in line.words:
            self._words.setdefault(word, {})[promise.n] = promise

    def leave(self, promise: Promise, person: str) -> None:
        self._with.get((promise.side, person), {}).pop(promise.n, None)

    def with_(self, side: str, person: str) -> list[Promise]:
        return list(self._with.get((side, person), {}).values())

    def drop(self, promise: Promise) -> None:
        for person in promise.everyone:
            self.leave(promise, person)
        for said in promise.said:
            for word in said.line.words:
                self._words.get(word, {}).pop(promise.n, None)

    def again(self, line: Line, side: str, persons: list[str]) -> Promise | None:
        """The newest promise of one person this sentence raises again. "Still waiting on Tom" is about whatever he
        already owes."""
        held = {n: p for person in persons for n, p in self._with.get((side, person), {}).items()}
        near = held if not line.words else {n for word in line.words for n in self._words.get(word, ()) if n in held}
        return next((held[n] for n in sorted(near, reverse=True) if _matches(held[n], line)), None)

    def could_settle(self, line: Line, persons: list[str]) -> list[Promise]:
        """What a sentence that says something happened could be about."""
        if line.words:
            near = {n: p for word in line.words for n, p in self._words.get(word, {}).items()}
            return [p for p in near.values() if not persons or set(persons) & set(p.owing)]
        found = {n: p for person in persons or [""] for side in (MINE, THEIRS) for n, p in self._with.get((side, person), {}).items()}
        return list(found.values())


class Ledger:
    """Every promise in the notes a session can see. Ask for one with `ledger`, which remembers it."""

    def __init__(self, session: Session, space: str | None = None) -> None:
        now = config.loaded_user_now()
        self.today = now.date()
        self._zone = now.tzinfo
        #: Nobody owes themselves: what a note says the writer took on by name is their own, and Tasks has it.
        name = who_key(address.loaded_name())
        self._me = {name, name.split(" ")[0]} if name else set()
        self._marks = rows.marks(session)
        self._hand = {entry_id for entry_id, _ in self._marks}
        self._notes = {}
        self.promises: list[Promise] = []
        #: Each guess the notes hold, with every note that says it (`ai/promises_guess.py`). The same words due on
        #: another day are another guess.
        self.guesses: dict[tuple[str, date], list[Said]] = {}
        self.people = _People(rows.people(session), rows.same_people(session))
        self._replay(self._read(session, rows.notes(session, space)))
        for promise in self.promises:
            self._mark(promise, None)

    def _read(self, session: Session, notes: list) -> list[tuple[Said, bool]]:
        read_here = _Notes(self._zone, frozenset(self.people.known), self._marks).read(session, notes)
        said = []
        for note in notes:
            lines, written = read_here.get(note.id, ((), None))
            if lines:
                self._notes[note.id] = note
            for line in lines:
                if line.side == THEIRS and who_key(line.who) in self._me:
                    continue
                self.people.meet(line)
                said.append((Said(note.id, line.written or written, line), note.archived_at is not None))
        return sorted(said, key=lambda one: one[0].at)

    def _replay(self, said: list[tuple[Said, bool]]) -> None:
        live = _Live()
        marked: dict[tuple[str, str], dict[int, Promise]] = {}
        for one, archived in said:
            if one.line.kind == "guesses":
                #: An archived note asks for nothing; an outcome already given there is still counted.
                if not archived or self._marks.get((one.entry_id, one.key), (ASKED,))[0] not in _WAITING:
                    self.guesses.setdefault((one.key, one.line.due), []).append(one)
            elif one.line.kind == "keeps":
                self._settle(live, one)
            elif one.line.kind == "repays":
                self._repay(live, one)
            elif not archived:  # an archived note asks for nothing, and what it says was done was done
                self._say(live, marked, one)

    def _say(self, live: _Live, marked: dict, one: Said) -> None:
        """One sentence that asks for something: a new promise, or an old one said again."""
        line = one.line
        persons = list(dict.fromkeys(self.people.spell(name) for name in line.names))
        keys = [(line.side, person) for person in persons]
        for promise in [p for key in keys for p in marked.get(key, {}).values()]:
            self._mark(promise, one.at)
            if promise.closed:
                live.drop(promise)
        promise = self._heard(live, one, persons)
        if promise is None:
            return
        live.add(promise, line)
        if one.entry_id in self._hand:
            for key in keys:
                marked.setdefault(key, {})[promise.n] = promise
        if line.box:
            promise.settled_by, promise.evidence, promise.settled_at = "tick", one, one.at
            live.drop(promise)

    def _heard(self, live: _Live, one: Said, persons: list) -> Promise | None:
        """The promise `one` is about: the live one said again, or a new one where the sentence makes one."""
        line = one.line
        promise = live.again(line, line.side, persons)
        if promise is not None:
            promise.said.append(one)
            if line.kind == "makes":
                promise.others.extend(p for p in persons if p not in promise.everyone)
        elif line.kind == "makes":
            promise = Promise(line.side, persons[0], [one], n=len(self.promises), others=persons[1:])
            self.promises.append(promise)
        return promise

    def _settle(self, live: _Live, one: Said) -> None:
        persons = [self.people.key(name) for name in one.line.names]
        for promise in live.could_settle(one.line, persons):
            if not _kept(promise, one.line, persons, self.people):
                continue
            state, at = self._marked(promise)
            if state == "open" and at is not None and at >= one.at:
                continue  # it was said not to be: only a newer note settles it
            #: What I owe two people is a thing each: "bought Nell's present" leaves Rowan's to buy. What two
            #: people owe me is one thing, and either of them can bring it.
            if promise.side == MINE and persons and set(promise.owing) - set(persons):
                for person in set(persons) & set(promise.owing):
                    promise.part_done[person] = one
                    live.leave(promise, person)
                continue
            promise.settled_by, promise.evidence, promise.settled_at = "note", one, one.at
            live.drop(promise)

    def _pay_off(self, live: _Live, money: list, left: float, one: Said) -> None:
        for promise in money:
            if left <= 0:
                break
            took = min(left, promise.money[1] - promise.paid)
            left -= took
            promise.paid += took
            promise.repaid.append(one)
            if promise.paid >= promise.money[1]:
                self._came_back(live, promise, one)

    def _repay(self, live: _Live, one: Said) -> None:
        """What has come back. A sum comes off the oldest debts first; no sum is all the money, or, for a thing, the
        one the same note speaks of, else the newest."""
        line = one.line
        person = self.people.key(line.who)
        held = sorted(live.with_(line.side, person), key=lambda p: p.n)
        back = [p for p in held if p.what.startswith("Give back") or (line.what and p.money)]
        money = [p for p in back if p.money]
        if line.what:
            self._pay_off(live, money, sum_of(line.what), one)
            return
        here = [p for p in back if p.said[-1].entry_id == one.entry_id]
        for promise in here[-1:] or (money if re.search(r"\bpaid\b|\brepaid\b|money", line.quote) else back[-1:]):
            promise.repaid.append(one)
            self._came_back(live, promise, one)

    def _came_back(self, live: _Live, promise: Promise, one: Said) -> None:
        promise.settled_by, promise.evidence, promise.settled_at = "note", one, one.at
        live.drop(promise)

    def _marked(self, promise: Promise) -> tuple[str | None, datetime | None]:
        """The newest mark on any sentence of it."""
        found = [self._marks[s.entry_id, s.key] for s in promise.said if s.entry_id in self._hand and (s.entry_id, s.key) in self._marks]
        return max(found, key=lambda mark: mark[1]) if found else (None, None)

    def _mark(self, promise: Promise, before: datetime | None) -> None:
        """Close a promise the person closed: at the end, or before a sentence written at `before`."""
        state, at = self._marked(promise)
        promise.mark = state
        if state is None or at is None or (before is not None and at > before):
            return
        if state == "dropped":
            promise.dropped = True
        elif state == "done" and promise.settled_by != "note":
            promise.settled_by, promise.settled_at = "you", at

    # -- what is asked of it ---------------------------------------------------

    def find(self, promise_id: str) -> Promise | None:
        return next((p for p in self.promises if p.id == promise_id), None)

    def of(self, state: str, side: str | None = None, person: str | None = None) -> list[Promise]:
        """The promises in one state, the one to look at first first."""
        found = [
            p
            for p in self.promises
            if p.state(self.today) == state and (side is None or p.side == side) and (person is None or person in p.owing)
        ]
        if state in ("settled", "dropped"):
            return sorted(found, key=lambda p: (p.settled_at or p.last), reverse=True)
        return sorted(found, key=self._urgency)

    def _urgency(self, promise: Promise) -> tuple:
        """Overdue, then due within the week, then raised more than once, then the oldest."""
        due = promise.due
        if due is not None and due <= self.today + timedelta(days=SOON_DAYS):
            return (0, due.toordinal(), promise.said[0].at)
        return (1, -promise.notes if promise.notes > 1 else 0, promise.said[0].at)

    def named_in(self, text: str) -> list[Promise]:
        """What is open with anybody `text` names, to have to hand before meeting them."""
        said = " ".join(re.findall(r"[^\W_]+", text.casefold()))
        words = f" {said} "
        everyone = {key for p in self.promises for key in p.owing}
        keys = {key for key in everyone if any(f" {name.casefold()} " in words for name in (key, *self.people.called(key)))}
        return [p for side in (MINE, THEIRS) for p in self.of("open", side) if keys & set(p.owing)]

    def title(self, entry_id: int) -> str:
        return note_title(self._notes[entry_id].content, size=60)

    def names(self, keys: list[str]) -> str:
        """"Nell", "Nell and Rowan", "Nell, Rowan and Sam"."""
        said = [self.name(key) for key in keys]
        return listed(said)

    def name(self, key: str) -> str:
        return self.people.name(key)

    def as_json(self, promise: Promise) -> dict:
        due = promise.due
        box = next((s for s in promise.said if s.line.box is not None), None)
        evidence = None
        if promise.settled_by:
            evidence = {"by": promise.settled_by, "at": promise.settled_at.isoformat() if promise.settled_at else None}
            if promise.evidence is not None and promise.settled_by != "you":
                evidence |= self._quoted(promise.evidence)
        return {
            "id": promise.id,
            "side": promise.side,
            "person": {"key": promise.owing[0], "name": self.names(promise.owing)},
            "people": [{"key": key, "name": self.name(key)} for key in promise.owing],
            "done_for": [{"name": self.name(key), **self._quoted(said)} for key, said in promise.part_done.items()] if not promise.settled_by else [],
            "guess": promise.guess,
            "what": promise.told,
            "state": promise.state(self.today),
            "said": [self._quoted(s) for s in promise.said],
            "times": promise.notes,
            "days": (self.today - promise.said[0].at.date()).days,
            "due": due.isoformat() if due else None,
            "overdue": due is not None and due < self.today and not promise.closed,
            "settled": evidence,
            "mark": promise.mark,
            "box": box is not None,
        }

    def _quoted(self, said: Said) -> dict:
        return {
            "entry_id": said.entry_id,
            "note_title": self.title(said.entry_id),
            "quote": said.line.quote,
            "at": said.at.isoformat(),
        }

    def guess_of(self, guess_id: str) -> list[Said]:
        """Every place the guess with this id is written, or nothing."""
        return next((all_ for all_ in self.guesses.values() if f"{all_[0].entry_id}-{all_[0].key}" == guess_id), [])

    def word_on(self, entry_id: int, key: str) -> str | None:
        """What the person has said of one sentence."""
        return self._marks.get((entry_id, key), (None,))[0]

    def guess_at(self, entry_id: int, key: str) -> list[Said]:
        """Every place the guess one sentence holds is written."""
        return next((all_ for all_ in self.guesses.values() if any((s.entry_id, s.key) == (entry_id, key) for s in all_)), [])

    def asks(self, entry_id: int, key: str) -> bool:
        """Whether that sentence's guess waits for its day, or is being asked."""
        copies = self.guess_at(entry_id, key)
        marks = [self._marks[s.entry_id, s.key] for s in copies if (s.entry_id, s.key) in self._marks]
        if not copies or any(state not in _WAITING for state, _ in marks):
            return False
        return copies[0].line.due >= self.today or self._asked_now(copies[0].line.due, marks)

    def guesses_json(self) -> dict:
        """`{due, later, later_total, told, score}`: the guesses whose day has gone and have no answer, those still ahead
        of it, those the person has answered (the newest answer first), and how they turned out. Each is asked once: one that was seen (`mark_asked`) and left is not
        asked again after that day, and one never seen in as long as a promise takes to go quiet is let go."""
        due, later, told, outcomes = [], [], [], Counter()
        for copies in self.guesses.values():
            said = copies[0]
            marks = [self._marks[s.entry_id, s.key] for s in copies if (s.entry_id, s.key) in self._marks]
            state, at = next((mark for mark in marks if mark[0] not in _WAITING), (None, None))
            if state is not None:
                outcomes[state] += 1
                told.append((at, said, state))
            elif said.line.due >= self.today:
                later.append(said)
            elif self._asked_now(said.line.due, marks):
                due.append(said)
        later.sort(key=lambda s: (s.line.due, s.at))
        score = {one: outcomes[one] for one in OUTCOMES}
        return {
            "due": [self._guess(s) for s in sorted(due, key=lambda s: (s.line.due, s.at))],
            "later": [self._guess(s) for s in later[:LATER]],
            "later_total": len(later),
            "told": [
                {**self._guess(s), "state": "dropped" if state == NOT_ONE else state, "past": s.line.due < self.today}
                for _, s, state in sorted(told, key=lambda one: one[0], reverse=True)[:LATER]
            ],
            "score": score if sum(score.values()) >= SCORE_FROM else None,
        }

    def _guess(self, said: Said) -> dict:
        return {"id": f"{said.entry_id}-{said.key}", "due": said.line.due.isoformat(), **self._quoted(said)}

    def _asked_now(self, due: date, marks: list[tuple[str, datetime]]) -> bool:
        """Whether a guess past its day is still put to the person. One marked by hand after its day waits from then."""
        if any(state == ASKED and self._day(at) != self.today for state, at in marks):
            return False
        since = max([due, *(self._day(at) for state, at in marks if state == GUESS)])
        return (self.today - since).days <= QUIET_DAYS

    def _day(self, at: datetime) -> date:
        return clock.aware_utc(at).astimezone(self._zone).date()

    def counts(self) -> dict[str, int]:
        found = Counter(p.state(self.today) for p in self.promises)
        return {state: found.get(state, 0) for state in STATES}


def ledger(session: Session, space: str | None = None) -> Ledger:
    """The ledger as the notes stand, from memory while no note, mark, name or day has changed. Read it, and change
    nothing in it: the next request may be handed the same one."""
    seen = rows.seen(session, space)
    if seen is None:
        return Ledger(session, space)
    now = config.loaded_user_now()
    key = (*seen, now.date(), str(now.tzinfo), address.loaded_name())
    return _LEDGERS.get(key) or _LEDGERS.put(key, Ledger(session, space))


def read_ahead(session: Session, turns: Turns) -> None:
    """Read every note's promises before anybody asks (`ai/warm_reads.py`): about a second at 2,000 notes, which was
    the first Statistics page's wait after a start (L-general-6751). It fills `_READ`; the ledger itself is quick."""
    known = frozenset(_People(rows.people(session), rows.same_people(session)).known)
    _Notes(config.loaded_user_now().tzinfo, known, rows.marks(session)).read(session, rows.notes(session), turns)



def listing(session: Session, state: str = "open", person: str = "", *, limit: int = 50, offset: int = 0) -> dict:
    """The promises in one state, both ways round, `limit` of each from `offset`: `{mine, theirs, totals, counts,
    people}`. `totals` is how many each column has with `person` or with everyone, `counts` how many are in each
    state, and `people` everyone in this state with how many are between you."""
    book = ledger(session)
    here = {MINE: book.of(state, MINE), THEIRS: book.of(state, THEIRS)}
    between = Counter(key for side in here.values() for p in side for key in p.owing)
    kept = {side: [p for p in found if not person or person in p.owing] for side, found in here.items()}
    people = [{"key": key, "name": book.people.name(key), "count": count} for key, count in between.items()]
    return {
        **{side: [book.as_json(p) for p in found[offset : offset + limit]] for side, found in kept.items()},
        "totals": {side: len(found) for side, found in kept.items()},
        "counts": book.counts(),
        "guesses": book.guesses_json(),
        "people": sorted(people, key=lambda one: one["name"].casefold()),
    }


def done_by_a_note(book: Ledger, text: str, entry_id: int | None, made: datetime) -> Promise | None:
    """The promise a later note settled that a reminder's words ask for again: "pay her", on the note the debt is in,
    or one naming the person ("pay Priyanka back"), which must be older than the settling. None while a matching one
    is still owed. A wrong tick offered costs more than one missed, so every other word has to be the promise's."""
    low = text.casefold()
    verb, rest = promises_deeds.longest(low)
    words = read.words_of(rest)
    found: Promise | None = None
    for promise in book.promises:
        linked = entry_id is not None and any(s.entry_id == entry_id for s in promise.said)
        if promise.dropped or not _asked_for(book, promise, low, words, linked, entry_id):
            continue
        if not promise.settled_by:
            if "" in promise.deeds or any(promises_deeds.settles(verb, deed) for deed in promise.deeds):
                return None
        elif promise.evidence and promises_deeds.settles(promise.evidence.line.deed, verb) and (linked or promise.settled_at >= made):
            found = promise
    return found


def _asked_for(book: Ledger, promise: Promise, low: str, words: frozenset[str], linked: bool, entry_id: int | None) -> bool:
    """Whether a reminder's words (`low`) are about this promise: its note or its person, and no word that is not its own."""
    names = [name.casefold() for key in promise.everyone for name in book.people.called(key)]
    named = [name for name in names if re.search(rf"\b{re.escape(name)}\b", low)]
    if not (linked or (named and entry_id is None)):
        return False
    rest = words.difference(*map(read.words_of, named))
    return not rest or any(rest <= s.line.words for s in promise.said)


def mark_guess(session: Session, copies: list[Said], state: str) -> None:
    """How a guess turned out: an outcome, "dropped" (none, or not worth asking), or "clear", which takes the word back.
    Every note that says it is marked, so binning the first does not ask it again. One marked by hand is a guess by its
    mark alone, so its word taken back leaves that."""
    now = clock.utc()
    by_hand = {"clear": GUESS, "dropped": NOT_ONE}
    for said in {(s.entry_id, s.key): s for s in copies}.values():
        word = by_hand.get(state, state) if said.line.by_hand else state
        if word == "clear":
            rows.unmark(session, said.entry_id, said.key)
        else:
            rows.mark(session, said.entry_id, said.key, word, now)


class NotMarked(ValueError):
    """Why the words picked in a note were not marked as a guess, said to the person."""


def _folded(text: str) -> str:
    """The words of a passage as they are read on the page: no link's address, no mark, no case."""
    return " ".join(re.findall(r"\w+", _LINKED.sub(r"\g<shown>", _WIKI.sub(r"\g<shown>", text)).replace("_", " ").casefold()))


def _the_sentence(content: str, words: str) -> str:
    """The one sentence of a note that `words`, picked on the page, are in, or that is whole inside them."""
    picked = _folded(words)
    said = {guess_key(one): one for one in read.sentences(content)}
    folded = {key: f" {_folded(one)} " for key, one in said.items()} if picked else {}
    for fits in (
        lambda one: f" {picked} " in one,
        lambda one: picked in one,  # a drag that began inside a word
        lambda one: one.strip() and one in f" {picked} ",
    ):
        found = [key for key, one in folded.items() if fits(one)]
        if len(found) == 1:
            return said[found[0]]
        if found:
            raise NotMarked("Those words are in more than one sentence. Select more of the one you mean.")
    raise NotMarked("Select words from one plain sentence of the note.")


def guess_by_hand(session: Session, entry_id: int, words: str) -> tuple[tuple[int, str], str, str | None]:
    """Mark the sentence `words` are in as a guess: which it is, whether it was "marked", is "waiting" for its day
    already or is "answered", and the word it held before, for Undo."""
    note = rows.readable(session, entry_id)
    if note is None:
        raise NotMarked("Guesses are only kept in ordinary notes: not a draft, a board, or a private or archived one.")
    quote = _the_sentence(note.content or "", words)
    here = entry_id, guess_key(quote)
    book = ledger(session)
    if any((s.entry_id, s.line.quote) == (entry_id, quote) for p in book.promises if not p.dropped for s in p.said):
        raise NotMarked("That is in Promises already, as a promise. Set it aside there first.")
    before = book.word_on(*here)
    if before in OUTCOMES:
        return here, "answered", before
    if book.asks(*here):
        return here, "waiting", before
    rows.mark(session, *here, GUESS, clock.utc())
    return here, "marked", before


def put_back(session: Session, copies: list[Said], entry_id: int, before: str | None) -> None:
    """Undo of `guess_by_hand`: the word its sentence held before, or none."""
    for key in {s.key for s in copies if s.entry_id == entry_id}:
        if before is None:
            rows.unmark(session, entry_id, key)
        else:
            rows.mark(session, entry_id, key, before, clock.utc())


def mark_asked(session: Session, book: Ledger, ids: list[str]) -> None:
    """These guesses have been seen. Only one that is due and holds no word yet is marked, so an answer is never lost to
    a late one of these, and seeing it twice does not ask it for another day."""
    due = {one["id"] for one in book.guesses_json()["due"]}
    held, now = {here for here, (state, _) in rows.marks(session).items() if state != GUESS}, clock.utc()
    for guess_id in due.intersection(ids):
        for entry_id, key in {(s.entry_id, s.key) for s in book.guess_of(guess_id)} - held:
            rows.mark(session, entry_id, key, ASKED, now)


def set_state(session: Session, promise: Promise, state: str) -> None:
    """The person's word on a promise: "done", "dropped", "open", or "clear", which takes their word back. Every
    sentence of it is marked, so binning the first note does not undo it."""
    now = clock.utc()
    for said in {(s.entry_id, s.key): s for s in promise.said}.values():
        if state == "clear":
            rows.unmark(session, said.entry_id, said.key)
        else:
            rows.mark(session, said.entry_id, said.key, state, now)
