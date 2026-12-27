"""What a later note changed in an earlier one: "Launch moves to 2 March", then "launch has to be 23 February now".

Chat could answer that when asked. Nothing else knew: the first note, the days offered for a reminder and the Timeline
all went on giving 2 March. This reads the changes once for the whole notebook, by rule and with no model, so every
surface says the same.

**A wrong pair costs more than a missed one**: it puts a day aside that still stands. So the later note has to say it
is changing something ("now", "moved to", "not Webflow", "cancelled"), both have to name the same thing in the same
words, and two notes that name different people or firms are about two things. A day already gone when the later note
was written was not moved by it.

Both sides are given as the sentences the person wrote, never as a claim of the app's own.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, datetime
from functools import cached_property

from sqlalchemy.orm import Session

from tessellate.ai import cite_marks, moved_line, realise, stance, study, supersede
from tessellate.ai.recognise_units import rated_sums
from tessellate.core import config, text_memo
from tessellate.core.database import note_commit, notes_written_since
from tessellate.core.sentence_end import LINE_MARK, SENTENCE_GAP
from tessellate.repo import promises as rows

DATE, AMOUNT, PICK, STATE, OFF = "date", "amount", "pick", "state", "off"
#: A day taken back: it only undoes the earlier changes of that day, and is never given out as a change itself.
BACK = "back"
#: Words that may move or call off a day and do not say so: the day stays, with them beside it.
DOUBT = "doubt"

_REPRICED = re.compile(
    r"\b(?:now|(?:goes|go|went|gone|going) (?:up|down)|ris(?:es|en|ing)|rose|increas\w+|(?:up|down) to|drop(?:s|ped)?|reduced|cut to|chang(?:e|es|ed)|instead)\b", re.I)
_RESTATED = re.compile(r"\b(?:now|no longer|chang(?:e|es|ed)|new)\b", re.I)
#: The value a change is away from: "from 2 March to 23 February", "not Webflow", "instead of 2 March".
_AWAY = re.compile(r"\b(?:from|not(?: on| by)?|instead of|rather than)\s+(?:the\s+|on\s+)?$", re.I)
#: Money that has changed hands is a record, not a figure that can be out of date.
_SPENT = re.compile(r"\b(?:paid|spent|bought|sent|received|transferred|charged|refunded)\b", re.I)
_CLAUSE = re.compile(r"[,;]\s+|\s+[-\u2013\u2014]\s+|\s+(?:because|since|but|so|as|while|and)\s+", re.I)
#: One value at a time: a second one takes the first one's place. A kitchen can be blue and painted.
_SINGLE = re.compile(r"\b(?:address|password|passcode|pin|code|number|phone|email|hours|days|room|gate|seat|desk|bay|username|landlord|manager|doctor|gp|deadline)\b", re.I)
_USE = r"(?i:decided (?:to use|on)|cho(?:se|osing|ose)|pick(?:ed)?|go(?:ing)? with|went with|settled on|us(?:e|ing))"
_THING = r"(?!(?i:an?|the|it|that|this|these|those|my|our|your|their|his|her|its|more|less|one|two|to|for|as|with)\b)[A-Za-z](?:[\w.+-]|['\u2019](?=\w))+(?:\s[A-Z][\w.+-]*)?"
#: What a pick is for: "Framer for the booking site".
_FOR = re.compile(r"\bfor\s+(?P<what>[^,;.!?]+)", re.I)
_PICKED = re.compile(rf"\b{_USE}\s+(?P<v>{_THING})")
_PICKS = (
    re.compile(rf"\b{_USE}\s+(?P<v>{_THING}),?\s+(?:not|instead of|rather than|over)\s+(?P<x>{_THING})"),
    re.compile(rf"\b(?i:not) {_USE}\s+(?P<x>{_THING})(?: (?i:after all|any ?more|now))?[,;.]?\s+(?:(?i:but|and)\s+)?{_USE}\s+(?P<v>{_THING})"),
    re.compile(rf"\b(?i:switch(?:ed|ing)?|mov(?:ed|ing)|chang(?:ed|ing)) from (?P<x>{_THING}) to (?P<v>{_THING})"),
    re.compile(rf"\b(?i:switch(?:ed|ing)?) to (?P<v>{_THING}) from (?P<x>{_THING})"),
    re.compile(rf"\b(?i:swapped|dropped) (?P<x>{_THING}) for (?P<v>{_THING})"),
)
#: What a clause says besides what it is about.
_ASIDE = {"its"} | frozenset(study.content_stems(
    "now new move moves moved moving push pushed pushes put back forward brought bring shift shifts shifted slip slips slipped reschedule rescheduled "
    "postpone postponed delay delayed delays change changes changed changing instead swapped have has had need needs will would should could must get gets "
    "got going goes went gone rise rises rose risen increase increased increases drop drops dropped reduced cut set say says said tell told ask asked "
    "fell through rang ring call called calling email emailed confirm confirmed think agreed decided due today tomorrow tonight week weeks month months year years day days "
    "date time morning afternoon evening cancelled canceled cancel off happening longer happen start starts started end ends finally actually sorry also still "
    "again original originally just until till later earlier first last next see let lets rough roughly about around extra plus total want wants wanted please"
))
#: Alone they name no one thing: a second meeting is not the first one moved.
_COMMON = frozenset(study.content_stems(
    "meeting call appointment chat visit lunch dinner coffee breakfast drinks session class lesson event thing delivery trip party interview review catchup "
    "budget price cost fee quote deposit payment bill deadline plan project work job list idea office room code number password hours site"
))
#: Said after the thing's own name they add nothing to it: "the dentist appointment" is the dentist.
SAYS_NO_MORE = frozenset(study.content_stems("appointment meeting call visit booking project site website birthday"))
_CAPITAL = re.compile(r"[A-Z][a-z\u00c0-\u024f]{2,}")
_OWNS = re.compile(r"['\u2019]s\s+[a-z]")
_DAYS_AND_MONTHS = frozenset(
    "monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december "
    "mon tue tues wed thu thur thurs fri sat sun jan feb mar apr jun jul aug sep sept oct nov dec christmas easter".split()
)


@dataclass(frozen=True)
class Note:
    id: int
    content: str
    at: datetime
    #: `(the words, the day and time they meant, a range's last day)`, as the note's dates were read the day it was written.
    dates: tuple[tuple[str, datetime, datetime | None], ...] = ()
    #: What it said before each edit, and when that edit was, oldest first.
    before: tuple[tuple[str, datetime], ...] = ()

    def wrote(self, sentence: str) -> datetime:
        """When this sentence was written: with the note, or by the edit that put it in."""
        at = self.at
        for content, edited in self.before:
            if sentence in content:
                return at
            at = edited
        return at

    @cached_property
    def told(self) -> frozenset[str]:
        return frozenset(study.content_stems(self.content))


@dataclass(frozen=True)
class Fact:
    note: Note
    kind: str
    about: frozenset[str]
    clause: str
    #: The sentence it was said in, as it was written.
    said: str
    #: Where in the note, so a line further down one note can change one above it.
    place: int
    value: object
    phrase: str = ""
    changes: bool = False
    #: Values it says it is moving away from.
    away: frozenset = frozenset()
    #: Which of the days its sentence gives the one thing: "flying out 8 January, back 11 January" is 0, then 1.
    turn: int = 0
    #: It says an earlier day stands again.
    restores: bool = False
    #: What its sentence says happened, read once (`ai/stance.py`).
    how: stance.Said | None = None

    #: Each is read off the fact once and kept with it: one fact is held against hundreds of others (a million pairs in
    #: 5,000 notes, 24 s of an unlock's reading ahead; L-general-10761).
    @cached_property
    def at(self) -> datetime:
        return self.note.wrote(self.said)

    @cached_property
    def numbers(self) -> frozenset[str]:
        return frozenset(w for w in self.about if w.isdigit())

    @cached_property
    def owners(self) -> frozenset[str]:
        return supersede._owners(self.clause)

    @cached_property
    def runs(self) -> list[list[str]]:
        """The stems of its clause, a list for each run of words with no stop in it."""
        return [study.content_stems(run) for run in re.split(r"[:;,.()]", self.clause)]

    @cached_property
    def phrase_words(self) -> frozenset[str]:
        return frozenset(re.findall(r"\w+", self.phrase.lower()))

    @property
    def quoted(self) -> str:
        """The part of the sentence that says it, or the whole of it when that part does not name what it is about."""
        says = self.phrase and self.phrase in self.clause
        return self.clause.strip(" .,;:") if says and self.clause in self.said else self.said


@dataclass(frozen=True)
class Change:
    kind: str
    was: Fact
    now: Fact

    @property
    def key(self) -> str:
        return f"moved:{self.was.note.id}:{self.now.note.id}"


#: `{the earlier note: [(which of the later note's facts, the change)]}` of one later note.
_Pairs = dict[int, list[tuple[int, Change]]]
#: A word that a name could be, written without its capital.
_SMALL = re.compile(r"\w{3,}")


def _small_words(content: str) -> set[str]:
    return {word for word in _SMALL.findall(content) if word == word.lower() and not word[0].isdigit()}


@dataclass(frozen=True)
class _Row:
    """One note as it was read."""

    #: Where it stands among the others: when it was written, then its number.
    place: tuple
    size: int
    #: None for a saved web page, somebody else's words, and for a note with none.
    note: Note | None


def _noted(rows: Iterable[_Row]) -> list[Note]:
    """The notes of `rows` that have words to read."""
    return [row.note for row in rows if row.note]


class _Book:
    """The notes as a whole, and which line of one changes which line of another.

    Never changed once made: `after` gives the book as it stands when some notes are written, looking again only at what
    those can touch. That is the pairs they are in, and the pairs of a note whose names are read otherwise now: "launch"
    is a name until somebody writes it small."""

    def __init__(self) -> None:
        self.rows: dict[int, _Row] = {}
        #: How many notes write a word small, and how many write it with a capital inside a sentence.
        self._small: Counter[str] = Counter()
        self._inside: Counter[str] = Counter()
        #: The names of each note they were asked of.
        self._names: dict[int, frozenset[str]] = {}
        #: The facts of each note that could change another, and what they do change, by its number.
        self._turning: dict[int, list[tuple[int, Fact]]] = {}
        self._pairs: dict[int, _Pairs] = {}

    def agrees(self, count: int, ids: int, size: int) -> bool:
        """Whether these are the notes the database counts: after a write nobody told of, all of them are read again."""
        return (len(self.rows), sum(self.rows), sum(row.size for row in self.rows.values())) == (count, ids, size)

    def after(self, written: set[int], rows: dict[int, _Row]) -> _Book:
        """This book with the notes `written` as `rows` has them; one that is not in `rows` is gone."""
        new = _Book()
        new.rows = {number: row for number, row in self.rows.items() if number not in written} | rows
        new._small, new._inside, new._names = self._small.copy(), self._inside.copy(), self._names.copy()
        gone = [self.rows[number] for number in written if number in self.rows]
        turned = new._recount(_noted(gone), _noted(rows.values()))
        again = written | new._renamed(written, turned)
        new._turning = {number: facts for number, facts in self._turning.items() if number not in again}
        new._pairs = {now: {was: found for was, found in pairs.items() if was not in again} for now, pairs in self._pairs.items() if now not in again}
        new._look_again(_noted(new.rows[number] for number in again if number in new.rows))
        return new

    def _look_again(self, fresh: list[Note]) -> None:
        """Pair the notes `fresh` with every note, both ways round."""
        self._pair(self._turning, fresh)
        turning = {note.id: facts for note in fresh if _may_change(note.content) and (facts := [(n, f) for n, f in enumerate(read(note)) if f.changes])}
        self._turning.update(turning)
        if turning:
            self._pair(turning, _noted(self.rows.values()))

    def _recount(self, gone: list[Note], come: list[Note]) -> set[str]:
        """Count the words of the notes that went and came; the words that were in no note and now are, or the other way."""
        turned: set[str] = set()
        for count, words in ((self._small, _small_words), (self._inside, lambda content: capitals(content)[0])):
            change: Counter[str] = Counter()
            for note in gone:
                change.subtract(words(note.content))
            for note in come:
                change.update(words(note.content))
            for word, by in change.items():
                before = count[word]
                if (before > 0) != (before + by > 0):
                    turned.add(word)
                count[word] = before + by
        return turned

    def _renamed(self, written: set[int], turned: set[str]) -> set[int]:
        """The other notes whose names are read otherwise since the words `turned`."""
        for number in written:
            self._names.pop(number, None)
        out = set()
        for number, names in list(self._names.items()):
            note = self.rows[number].note
            if not turned.isdisjoint(frozenset().union(*capitals(note.content))):
                del self._names[number]
                if self.names(note) != names:
                    out.add(number)
        return out

    def _pair(self, turning: dict[int, list[tuple[int, Fact]]], notes: list[Note]) -> None:
        """Every fact of `turning` that changes one in `notes`."""
        lowered = [(note, note.content.lower()) for note in notes]
        for number, facts in turning.items():
            for n, now in facts:
                for other in _could_name(now, lowered):
                    for was in read(other):
                        if kind := self._does(now, was):
                            self._pairs.setdefault(number, {}).setdefault(other.id, []).append((n, Change(kind, was, now)))

    def _does(self, now: Fact, was: Fact) -> str:
        """What the later `now` does to `was`: changes it (the kind of change), takes it back (`BACK`), or "" for nothing."""
        if not _later(now, was) or was.kind in (DOUBT, BACK, OFF):
            return ""
        if now.kind in (DOUBT, OFF, BACK):
            return self._says_of(was, now)
        if _replaces(was, now, self):
            return now.kind
        if now.kind == DATE and was.kind == DATE and now.how and now.how.kind == stance.MOVED and _said_of(was, now, self) == DOUBT:
            return DOUBT
        return BACK if now.restores and _takes_back(was, now, self) and _said_of(was, now, self) == DATE else ""

    def _says_of(self, was: Fact, now: Fact) -> str:
        """What a line that only says off, back on or maybe does to `was`."""
        if now.kind == DOUBT:
            return DOUBT if _doubtful(was, now) else ""
        return _said_of(was, now, self) if was.kind == DATE else ""

    @property
    def notes(self) -> list[Note]:
        return _noted(self.rows[number] for number in self._in_order(self.rows))

    def of(self, note: Note) -> tuple[Fact, ...]:
        return read(note)

    def names(self, note: Note) -> frozenset[str]:
        """The people, firms and products a note names: words written with a capital inside a sentence, and never without."""
        if note.id not in self._names:
            inside, opens = capitals(note.content)
            #: A word that opens a line is a name when it has its capital inside a sentence somewhere else.
            words = inside | {w for w in opens if self._inside[w] > 0}
            self._names[note.id] = frozenset(w for w in words if w not in _DAYS_AND_MONTHS and self._small[w] <= 0)
        return self._names[note.id]

    def changes(self) -> list[Change]:
        """Every fact a later note (or a later line of its own) changed, each once, with the newest that did."""
        said = [c for number in self._in_order(self._pairs) for found in self._pairs[number].values() for _, c in found if c.kind != DOUBT]
        firm: dict[tuple, Change] = {}
        #: In the order they were said: the latest of them counts.
        for change in sorted(said, key=lambda c: (c.now.at, c.now.note.id, c.now.place, c.was.at)):
            _weigh(change, firm)
        return sorted(firm.values(), key=lambda c: (c.now.at, c.now.note.id, c.was.at))

    def doubts(self) -> list[Change]:
        """The days a later line may have moved or called off and does not say so."""
        return [c for pairs in self._pairs.values() for found in pairs.values() for _, c in found if c.kind == DOUBT]

    def _in_order(self, notes: Iterable[int]) -> list[int]:
        return sorted(notes, key=lambda number: self.rows[number].place)


def _weigh(change: Change, firm: dict[tuple, Change]) -> None:
    """One more thing said of a day: off and moved take it, back on returns it."""
    was = change.was
    key = (was.note.id, was.place, was.kind, was.phrase)
    if change.kind != BACK:
        if key not in firm or not _leaves_the_move(firm[key], change):
            firm[key] = change
    elif key in firm and (change.now.how.thing or _later_than_all(firm[key], firm)):
        #: "It is not cancelled" names nothing: it answers the newest word only.
        del firm[key]


def _later_than_all(held: Change, firm: dict[tuple, Change]) -> bool:
    return not any(_later(other.now, held.now) for other in firm.values())


def _leaves_the_move(held: Change, change: Change) -> bool:
    """"The recital on 29 December is off", said of the day it has already left, leaves the move standing."""
    off = change.kind == OFF and change.now.value
    return held.kind == DATE and bool(off) and change.now.value.date() == change.was.value.date()


@text_memo.lru(4096)
def capitals(content: str) -> tuple[frozenset[str], frozenset[str]]:
    """The words written with a capital inside a sentence, and those that open one."""
    inside: set[str] = set()
    opens: set[str] = set()
    for _, sentence in _sentences(content, ticked=True):
        for m in _CAPITAL.finditer(sentence):
            #: "Priya's party" opens with a name, "launch" in "Launch is 2 March" may not be one.
            owns = _OWNS.match(sentence, m.end()) and study.content_stems(m.group())
            opening = not owns and (not re.search(r"\w", sentence[: m.start()]) or sentence[: m.start()].rstrip().endswith(":"))
            (opens if opening else inside).add(m.group().lower())
    return frozenset(inside), frozenset(opens)


def _about(clause: str, *without: str) -> frozenset[str]:
    for words in without:
        clause = clause.replace(words, " ")
    for money in rated_sums(clause):
        clause = clause.replace(money.said, " ")
    return frozenset(w for w in study.content_stems(clause) if w not in _ASIDE and not (w.isdigit() and len(w) < 3))


def _sentences(content: str, *, ticked: bool = False) -> list[tuple[int, str]]:
    """Each sentence with where its line starts, its list mark taken off; a ticked line is done with and says nothing now."""
    out = []
    start = 0
    for line in content.split("\n"):
        lead = LINE_MARK.match(line)
        if ticked or (lead.group("box") or " ") == " ":
            out += [(start, s.strip()) for s in SENTENCE_GAP.split(line[lead.end():]) if s.strip()]
        start += len(line) + 1
    return out


def _clauses(sentence: str) -> list[tuple[str, str]]:
    """Each clause with the ones before it, for one that says only "it's now the 9th"."""
    out: list[tuple[str, str]] = []
    before = ""
    for clause in _CLAUSE.split(sentence):
        if clause and clause.strip():
            out.append((clause.strip(), before))
            before = f"{before}, {clause.strip()}" if before else clause.strip()
    return out


def _named(clause: str, before: str, *phrases: str) -> tuple[frozenset[str], str]:
    """What the clause is about, or what the ones before it were when it names nothing itself."""
    about = _about(clause, *phrases)
    if about or not before:
        return about, clause
    nearest = before.rsplit(", ", 1)[-1]
    return (_about(nearest, *phrases), nearest) if _about(nearest, *phrases) else (_about(before, *phrases), before)


def _landed(phrase: str, at: datetime, moved: bool, here: list) -> tuple[datetime, bool]:
    """The day a phrase means. "Pushed from 2 March to 9 March" is read as a range; said of a move, it lands on its last day."""
    until = next((last for words, _, last in here if words == phrase), None)
    if until and moved and phrase.lower().startswith("from "):
        return until, True
    return at, False


def _said_so(words: re.Pattern, sentence: str, clause: str = "") -> bool:
    """Whether `words` are in the sentence (in `clause` of it) and asserted there."""
    found = words.search(clause or sentence)
    return bool(found) and stance.asserted(sentence, max(sentence.find(clause), 0) + found.start())


def _turns(how: stance.Said | None) -> tuple[bool, bool]:
    """Whether the line says a move, and whether it says the thing is back."""
    return (how.kind == stance.MOVED, how.kind == stance.BACK) if how else (False, False)


def _called(about: frozenset[str], how: stance.Said | None, restores: bool) -> frozenset[str]:
    #: "Rang the vet, appointment moved": the vet is named in the clause before. "After all" names nothing.
    return how.thing or about if how and (restores or about <= stance.GENERIC) else about


def _date(note: Note, place: int, sentence: str, clause: str, before: str, here: list, how: stance.Said | None) -> Fact | None:
    held = [(phrase, at) for phrase, at, _ in here if phrase in clause]
    away = [at for phrase, at in held if _AWAY.search(clause[: clause.find(phrase)])]
    stays = [(phrase, at) for phrase, at in held if at not in away]
    if not stays:
        return None
    phrase, first = stays[-1]
    moved, restores = _turns(how)
    at, ranged = _landed(phrase, first, moved, here)
    about, words = _named(clause, before, *(p for p, _, _ in here))
    about = _called(about, how, restores)
    gone = frozenset([*away, first] if ranged else away)
    return Fact(note, DATE, about, words, sentence, place, at, phrase, moved or restores, gone, restores=restores, how=how)


def _dates(note: Note, place: int, sentence: str, how: stance.Said | None) -> list[Fact]:
    here = [(phrase.strip(" .,;"), at, until) for phrase, at, until in note.dates if phrase.strip(" .,;") in sentence]
    if not here:
        return []
    out: list[Fact] = []
    for clause, before in _clauses(sentence):
        if fact := _date(note, place, sentence, clause, before, here, how):
            out.append(replace(fact, turn=sum(f.clause == fact.clause for f in out)))
    return out


def _amounts(note: Note, place: int, sentence: str) -> list[Fact]:
    out = []
    #: Over the whole sentence: "now £4,650, not £4,200" is two clauses.
    away = frozenset(m.value for m in rated_sums(sentence) if _AWAY.search(sentence[: m.start]))
    for clause, before in _clauses(sentence):
        held = rated_sums(clause)
        if not held or _SPENT.search(clause):
            continue
        stays = [m for m in held if m.value not in away]
        #: Two figures side by side are a breakdown ("setup £1,200, plus £300 for photos").
        if len(stays) != 1:
            continue
        about, words = _named(clause, before, stays[0].said)
        out.append(Fact(note, AMOUNT, about, words, sentence, place, stays[0].value, stays[0].said, _said_so(_REPRICED, sentence, clause), away))
    return out


def _picks(note: Note, place: int, sentence: str) -> list[Fact]:
    about = frozenset(w for m in _FOR.finditer(sentence) for w in _about(m.group("what")))
    for shape in _PICKS:
        if m := shape.search(sentence):
            return [Fact(note, PICK, about, sentence, sentence, place, m.group("v").lower(), m.group("v"), True, frozenset({m.group("x").lower()}))]
    m = _PICKED.search(sentence)
    return [Fact(note, PICK, about, sentence, sentence, place, m.group("v").lower(), m.group("v"))] if m else []


_COLOUR = r"(?:blue|grey|gray|green|red|yellow|white|black|pink|purple|orange|brown|cream|beige|teal|navy)"
_COLOURS = re.compile(rf"\b{_COLOUR}\b", re.I)
_COLOUR_AWAY = re.compile(rf"\b(?:not|instead of|rather than)\s+({_COLOUR})\b", re.I)
#: A colour is something's: without one of these words "Lena Grey is coming" is a colour.
_PAINTED = re.compile(r"\b(?:paint(?:ed|ing|s)?|colou?r(?:ed|s)?|going to be|will be|is|be)\b", re.I)
#: What is said of a colour that is no part of the thing's name.
_OF_COLOUR = re.compile(r"\b(?:paint(?:ed|ing|s)?|colou?r(?:ed|s)?|going|mind|decided|want(?:ed|s)?)\b", re.I)


def _colours(note: Note, place: int, sentence: str) -> list[Fact]:
    """"Paint the hallway blue", then "the hallway will be grey, not blue": one colour that stands, and what it was."""
    away = frozenset(c.lower() for c in _COLOUR_AWAY.findall(sentence))
    stays = [c.lower() for c in _COLOURS.findall(sentence) if c.lower() not in away]
    if len(set(stays)) != 1 or not _PAINTED.search(sentence) or not stance.asserted(sentence):
        return []
    about = _about(_OF_COLOUR.sub(" ", _COLOURS.sub(" ", sentence)))
    changes = bool(away or _RESTATED.search(sentence))
    return [Fact(note, STATE, about, sentence, sentence, place, stays[0], stays[0], changes, away)]


def _states(note: Note, place: int, sentence: str) -> list[Fact]:
    state = supersede._state(sentence.rstrip(".!?"))
    if state is None or rated_sums(sentence) or not _SINGLE.search(sentence[: sentence.find(state[1])]):
        return []
    return [Fact(note, STATE, state[0], sentence, sentence, place, state[1].lower(), state[1], _said_so(_RESTATED, sentence))]


def _stance(note: Note, place: int, sentence: str) -> stance.Said | None:
    """What this line says happened; another's words, quoted with ">", say nothing."""
    if note.content[place:].lstrip().startswith(">"):
        return None
    return stance.read(sentence, tuple(p.strip(" .,;") for p, _, _ in note.dates if p.strip(" .,;") in sentence))


def _verdict(note: Note, place: int, sentence: str, how: stance.Said) -> Fact:
    """A line that calls something off, puts it back on, or may do either."""
    old = next((at for day in how.days for p, at, _ in note.dates if p.strip(" .,;") == day), None)
    kind = {stance.OFF: OFF, stance.BACK: BACK, stance.UNSURE: DOUBT}[how.kind]
    return Fact(note, kind, how.thing, sentence, sentence, place, old, "", True, how=how)


@text_memo.lru(8192)
def read(note: Note) -> tuple[Fact, ...]:
    """What a note says that a later one could change, and what it changes itself."""
    out: list[Fact] = []
    for place, sentence in _sentences(note.content):
        how = _stance(note, place, sentence)
        if how and how.kind in (stance.OFF, stance.BACK, stance.UNSURE):
            out.append(_verdict(note, place, sentence, how))
            if how.kind == stance.OFF:
                continue
        out += [*_dates(note, place, sentence, how), *_amounts(note, place, sentence), *_picks(note, place, sentence)]
        out += _states(note, place, sentence) or _colours(note, place, sentence)
    return tuple(out)


#: Any of these words, or the note changes nothing and is not read for it.
_ANY_CHANGE = re.compile("|".join(p.pattern for p in (stance.MAY, _REPRICED, _RESTATED)) + r"|\b(?:not|rather than|over|switch\w*|dropped)\b", re.I)


@text_memo.lru(8192)
def _may_change(content: str) -> bool:
    return _ANY_CHANGE.search(content) is not None


def _follows(f: Fact, one: str, about: frozenset[str]) -> bool:
    """Whether a stem of `about` comes straight after `one`, with no stop between ("the Lisbon trip: flying out" is no compound)."""
    return any(first == one and after in about for run in f.runs for first, after in zip(run, run[1:], strict=False))


def _apart(was: Fact, now: Fact, names: list[frozenset[str]]) -> bool:
    """Whether a number, an owner or a name says these are two things ("invoice 102", "Sam's call", "the Kiln site")."""
    if was.numbers and now.numbers and not was.numbers & now.numbers:
        return True
    if was.owners and now.owners and was.owners != now.owners:
        return True
    return all(names) and not names[0] & names[1] and was.note.id != now.note.id


@text_memo.lru(8192)
def _stems(name: str) -> tuple[str, ...]:
    return tuple(study.content_stems(name))


def _more_said(f: Fact, other: Fact, shared: frozenset[str], called: frozenset[str]) -> bool:
    """"Launch party" is not the launch, and a "soft launch" is one only where both notes speak of it."""
    extra = f.about - other.about - called - SAYS_NO_MORE
    if not extra:
        return False
    if any(_follows(f, one, extra) for one in shared):
        return True
    return any(one not in other.note.told and _follows(f, one, shared) for one in extra)


def _one_thing(was: Fact, now: Fact, book: _Book) -> bool:
    """Whether both name the same thing in the same words."""
    if not was.about & now.about:
        return False
    names = [book.names(f.note) - f.phrase_words for f in (was, now)]
    if _apart(was, now, names):
        return False
    called = frozenset(stem for name in names[0] | names[1] for stem in _stems(name))
    shared = (was.about & now.about) - called
    #: The same person or place in both lets a little more be said around the thing.
    enough = 0.5 if names[0] & names[1] else 0.6
    if not shared or len(shared) / min(len(f.about - called) for f in (was, now)) < enough:
        return False
    #: "Not £4,200" names what it replaces, so what else each says of the fence sets nothing apart.
    if was.value not in now.away and (_more_said(was, now, shared, called) or _more_said(now, was, shared, called)):
        return False
    return not shared <= _COMMON or bool(names[0] & names[1]) or was.note.id == now.note.id


def _repriced(was: Fact, now: Fact, book: _Book) -> bool:
    (sign, amount, per), (new_sign, new_amount, new_per) = was.value, now.value
    return sign == new_sign and amount != new_amount and (per == new_per or not per or not new_per) and _one_thing(was, now, book)


def _repicked(was: Fact, now: Fact, book: _Book) -> bool:
    if was.about and now.about and not was.about & now.about:
        return False
    return was.value in now.away and not (was.changes and now.value in was.away)


def _moved_day(was: Fact, now: Fact, book: _Book) -> bool:
    ahead = was.value in now.away or was.value.date() >= now.at.date() or _rolls_on(was, now)
    return was.turn == now.turn and ahead and _said_of(was, now, book) == DATE


def _rolls_on(was: Fact, now: Fact) -> bool:
    """"Launch is 2 February", written in July and moved to 26 January: a day with no year that was read as the
    one just gone, where the new day sits beside next year's."""
    return not re.search(r"\d{4}", was.phrase) and abs((now.value - was.value).days - 365) <= 45


def _on_its_day(was: Fact, days: tuple, now: Fact) -> bool:
    """Whether every day the words name the thing by is this one: "on the 30th", "Wednesday", "tonight"."""
    day = was.value.date()
    for named in days:
        if isinstance(named, str):
            if not any(at.date() == day for p, at, _ in now.note.dates if p.strip(" .,;") == named):
                return False
        elif {"weekday": day.weekday(), "month": day.month, "day": day.day, "in": (day - now.at.date()).days}[named[0]] != named[1]:
            return False
    return True


def _said_of(was: Fact, now: Fact, book: _Book) -> str:
    """What `now` does to the day of `was`: its own kind when the words name this very thing and day, DOUBT when they
    name it among words the plan does not have, "" when they are about something else."""
    how = now.how
    if how is None:
        return now.kind if _one_thing(was, now, book) else ""
    if now.kind != DATE and was.value.date() < now.at.date():
        return ""
    owned = _whose(was, now)
    if owned is not None:
        return owned
    return _names_it(was, now, book)


def _names_it(was: Fact, now: Fact, book: _Book) -> str:
    """`_said_of` by the words: the thing, then the days it is named by."""
    how = now.how
    names = [book.names(f.note) for f in (was, now)]
    known = frozenset(study.content_stems(was.said)) | frozenset(stem for name in names[0] for stem in _stems(name))
    thing = how.thing - (stance.GENERIC - was.about)
    if not thing:
        #: "It is back on" answers whatever was last called off; "the appointment moved" names nothing.
        return BACK if now.kind == BACK else ""
    if not thing & was.about or _apart(was, now, [n - f.phrase_words for n, f in zip(names, (was, now), strict=True)]):
        return ""
    extra = not thing <= known | SAYS_NO_MORE
    #: A move may say "not 2 March", an old day it names must still be this one; "back on" names the day it returns to.
    if not (how.kind == stance.BACK and now.kind == DATE) and not _on_its_day(was, how.days, now):
        return DOUBT if extra else ""
    return DOUBT if extra or _any_such(thing, names, was, now) else now.kind


def _any_such(thing: frozenset[str], names: list, was: Fact, now: Fact) -> bool:
    """"The meeting is cancelled" is any meeting."""
    return thing <= _COMMON and not names[0] & names[1] and was.note.id != now.note.id


def _restated(was: Fact, now: Fact, book: _Book) -> bool:
    if _COLOURS.fullmatch(str(now.value)):
        return _COLOURS.fullmatch(str(was.value)) is not None and (not now.away or was.value in now.away) and _one_thing(was, now, book)
    alike = supersede._same(was.about, now.about) and supersede._kind(was.phrase) == supersede._kind(now.phrase)
    return alike and _one_thing(was, now, book)


_MINE = re.compile(r"\b(?:my|our)\s+([\w-]+)", re.I)


def _mine(f: Fact) -> bool:
    """"My pilates": the thing itself is said to be yours ("changed my mind" says nothing of it)."""
    return any(f.about.intersection(study.content_stems(word)) for word in _MINE.findall(f.clause))


def _whose(was: Fact, now: Fact) -> str | None:
    """What a day of one owner and a change said of another's do: nothing, a doubt, or None where owners do not decide."""
    if was.kind != DATE or now.kind not in (DATE, OFF, BACK):
        return None
    if supersede._owners(was.clause):
        return "" if _mine(now) else None
    if not supersede._owners(now.clause):
        return None
    #: "Ines's pilates is cancelled" is not said of "my pilates", and may not be of "pilates".
    if _mine(was):
        return ""
    return (DOUBT if _doubtful(was, now) else "") if now.kind == OFF else None


def _doubtful(was: Fact, now: Fact) -> bool:
    """Whether the unsure words name the thing this day is of."""
    if was.kind != DATE or was.value.date() < now.at.date() or not was.about:
        return False
    owners = supersede._owners(now.clause)
    if owners and (owners != supersede._owners(was.clause)) and (supersede._owners(was.clause) or _mine(was)):
        return False
    return was.about <= frozenset(study.content_stems(now.said))


def _takes_back(was: Fact, now: Fact, book: _Book) -> bool:
    """"Vet visit is back on 6 January": the day `was` gave, said again of the same thing and the same person's."""
    same = was.kind == now.kind == DATE and was.turn == now.turn and was.value.date() == now.value.date()
    return same and supersede._owners(was.clause) == supersede._owners(now.clause) and _one_thing(was, now, book)


_REPLACES = {DATE: _moved_day, AMOUNT: _repriced, PICK: _repicked, STATE: _restated}


def _replaces(was: Fact, now: Fact, book: _Book) -> bool:
    if now.restores and (supersede._owners(was.clause) != supersede._owners(now.clause) or (was.kind == DATE and was.value.date() == now.value.date())):
        return False
    return was.kind == now.kind and was.value != now.value and _REPLACES[now.kind](was, now, book)


def _later(now: Fact, was: Fact) -> bool:
    return (now.at, now.note.id, now.place) > (was.at, was.note.id, was.place)


def _could_name(now: Fact, lowered: list[tuple[Note, str]]) -> list[Note]:
    """The notes that hold a word of what the change is about; the rest are not read for it."""
    words = [w for w in now.about if len(w) > 2] or [str(x) for x in now.away if isinstance(x, str)]
    if now.kind == BACK and now.about <= stance.GENERIC:
        words = [""]
    return [note for note, text in lowered if any(w in text for w in words)]


def _book(rows: dict[int, _Row]) -> _Book:
    return _Book().after(set(rows), rows)


def changes(notes: list[Note]) -> list[Change]:
    """What the notes of one list, oldest first, changed in each other."""
    return _book({note.id: _Row((n,), len(note.content), note) for n, note in enumerate(notes)}).changes()


def spoken(change: Change, today: date) -> str:
    """The change as a sentence for chat, both sides in the person's own words."""
    was, now = change.was, change.now
    old, new = ({"id": f.note.id, "content": f.note.content} for f in (was, now))
    if was.note.id == now.note.id:
        said = f"{cite_marks.named(old, was.note.at.date(), today)} says “{was.quoted}” and then “{now.quoted}”."
    else:
        said = f"{cite_marks.says(new, f'“{now.quoted}”', now.at.date(), today)}; before that, {cite_marks.says(old, f'“{was.quoted}”', was.at.date(), today, verb='said')}."
    return realise.opening(said)


def _wall(moment: datetime) -> datetime:
    return config.loaded_users_clock(moment).replace(tzinfo=None)


#: More changed notes than this and all are read: an import, a sync, a bulk change.
_FEW = 200


def _read(session: Session, only: list[int] | None = None) -> dict[int, _Row]:
    """The notes a session may read (or those of `only`), each with its dates and what it said before an edit."""
    dates: dict[int, list[tuple]] = {}
    for entry_id, phrase, at, until in rows.named_days(session, only):
        dates.setdefault(entry_id, []).append((phrase, at.replace(tzinfo=None), until and until.replace(tzinfo=None)))
    pages = rows.saved_pages(session, only)
    found = rows.notes(session, only=only)
    #: An archived note is put away: what it moved or called off no longer counts.
    own = {row.id for row in found if row.content and row.id not in pages and not row.archived_at}
    before = rows.versions(session, [row.id for row in found if row.id in own and row.edited_at])

    def note(row) -> Note:  # noqa: ANN001
        said = tuple((content, _wall(at)) for content, at in before.get(row.id, ()))
        return Note(row.id, row.content, _wall(row.created_at), tuple(dates.get(row.id, ())), said)

    return {row.id: _Row((row.created_at, row.id), len(row.content or ""), note(row) if row.id in own else None) for row in found}


def _caught_up(session: Session, who: tuple, tally: tuple[int, int, int]) -> _Book:
    """The book of every note `who` may read, from the one kept: only the notes written since are read again."""
    commit = note_commit()
    kept: tuple[int, _Book] | None = _BOOKS.get(who)
    written = notes_written_since(kept[0]) if kept else None
    if written is not None and len(written) <= _FEW:
        book = kept[1].after(written, _read(session, sorted(written))) if written else kept[1]
        if book.agrees(*tally):
            _BOOKS.put(who, (commit, book))
            return book
    return _BOOKS.put(who, (commit, _book(_read(session))))[1]


def book(session: Session) -> _Book:
    """The notes a session may read with their facts and names, for a reader that joins two of them."""
    seen = rows.notes_state(session)
    if seen is None:
        #: This session holds writes nobody else can see yet, so nothing of it is kept.
        return _book(_read(session))
    return _caught_up(session, (*seen.reader, str(config.loaded_user_now().tzinfo)), seen.tally)


class Ledger:
    """Every change between the notes a session may read, looked up by either note."""

    def __init__(self, book: _Book) -> None:
        self.changes = book.changes()
        self.of: dict[int, list[Change]] = {}
        for change in self.changes:
            for note_id in {change.was.note.id, change.now.note.id}:
                self.of.setdefault(note_id, []).append(change)
        #: The lines that leave a day in doubt, and `{(note, day): the words}` of them.
        self.doubted = book.doubts()
        self.doubts = {(c.was.note.id, c.was.value.date()): c.now.said for c in self.doubted}
        #: "Pushed from 2 March to 9 March" was read as eight days: the one it landed on.
        self.landed = {(c.now.note.id, c.now.phrase): c.now.value for c in self.changes if c.kind == DATE and c.now.phrase.lower().startswith("from ")}
        self._days = {(c.was.note.id, c.was.value.date()): c for c in self.changes if c.kind in (DATE, OFF)}

    def moved_here(self, note_id: int, day: date, no: set[str]) -> list[int]:
        """The notes whose day this one moved to `day`: a reminder of theirs set for it is this day's too."""
        return [c.was.note.id for c in self.of.get(note_id, ()) if c.kind == DATE and c.now.note.id == note_id and c.now.value.date() == day and c.key not in no]

    def gone_days(self, no: set[str]) -> dict[int, dict[date, moved_line.Gone]]:
        """What a list of what is coming must leave out of each note's days: the thing moved away from or called off
        (there also on the line that calls it off)."""
        out: dict[int, dict[date, moved_line.Gone]] = {}
        for change in self.changes:
            if change.kind not in (DATE, OFF) or change.key in no:
                continue
            was, now = change.was, change.now
            day = was.value.date()
            out.setdefault(was.note.id, {}).setdefault(day, moved_line.Gone()).append((was.said, was.about, now.said))
            if change.kind == OFF and now.value:
                out.setdefault(now.note.id, {}).setdefault(now.value.date(), moved_line.Gone()).append((now.said, now.about or was.about, ""))
        for (note_id, day), said in self.doubts.items():
            out.setdefault(note_id, {}).setdefault(day, moved_line.Gone()).doubt = said
        return out

    def holds_more(self, change: Change) -> bool:
        """Whether the note that lost this day still has something else on it."""
        day, note = change.was.value.date(), change.was.note
        words = [phrase.strip(" .,;") for phrase, at, _ in note.dates if at.date() == day]
        gone = [(change.was.said, change.was.about, change.now.said)]
        return any(moved_line.still(s, gone) is not None for _, s in _sentences(note.content) if any(w in s for w in words))

    def moved_day(self, note_id: int, day: date, no: set[str]) -> Change | None:
        """What a later line did to a day this note names: moved it, or called it off. `no`: the changes said not to be."""
        change = self._days.get((note_id, day))
        return None if change is None or change.key in no else change


_KEEP = 4
_LEDGERS = text_memo.Rows(_KEEP)
_BOOKS = text_memo.Rows(_KEEP)


def ledger(session: Session) -> Ledger:
    """The changes as the notes stand, from memory while no note has changed. Read it, and change nothing in it."""
    seen = rows.notes_state(session)
    if seen is None:
        return Ledger(book(session))
    zone = str(config.loaded_user_now().tzinfo)
    key = (*seen, zone)
    found = _LEDGERS.get(key)
    if found is None:
        found = _LEDGERS.put(key, Ledger(book(session)))
    return found
