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
from dataclasses import dataclass, field, replace
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import realise
from tessellate.ai import cite_marks, study, supersede
from tessellate.core import config, text_memo
from tessellate.core.sentence_end import LINE_MARK, SENTENCE_GAP
from tessellate.repo import promises as rows

DATE, AMOUNT, PICK, STATE, OFF = "date", "amount", "pick", "state", "off"

_MOVED = re.compile(
    r"\b(?:now|mov(?:e|es|ed|ing)|push(?:ed|es)?|put (?:back|off|forward)|br(?:ought|ing) forward|shift(?:s|ed)?|slip(?:s|ped)?|reschedul\w+"
    r"|postpon\w+|delay(?:s|ed)?|chang(?:e|es|ed|ing)|instead|swapped|new date)\b|\bnot (?:on |by )?(?:the )?\d", re.I)
_REPRICED = re.compile(
    r"\b(?:now|(?:goes|go|went|gone|going) (?:up|down)|ris(?:es|en|ing)|rose|increas\w+|(?:up|down) to|drop(?:s|ped)?|reduced|cut to|chang(?:e|es|ed)|instead)\b", re.I)
_OFF = re.compile(r"\b(?:cancel(?:led|ed|s)|call(?:ed)? off|not happening|no longer happening|(?:is|are|'s) off(?= *(?:$|[,.;!]|now\b))|fell through)", re.I)
_RESTATED = re.compile(r"\b(?:now|no longer|chang(?:e|es|ed)|new)\b", re.I)
#: The value a change is away from: "from 2 March to 23 February", "not Webflow", "instead of 2 March".
_AWAY = re.compile(r"\b(?:from|not(?: on| by)?|instead of|rather than)\s+(?:the\s+|on\s+)?$", re.I)
_MONEY = re.compile(r"(?P<c>[£$€])\s?(?P<n>\d[\d,]*(?:\.\d{1,2})?)(?P<k>k\b)?(?:\s*(?:an?|per|/)\s*(?P<per>month|week|year|day|hour)\b)?", re.I)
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
    "rang ring call called calling email emailed confirm confirmed think agreed decided due today tomorrow tonight week weeks month months year years day days "
    "date time morning afternoon evening cancelled canceled cancel off happening longer happen start starts started end ends finally actually sorry also still "
    "just until till later earlier first last next see let lets rough roughly about around extra plus total want wants wanted please"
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

    @property
    def at(self) -> datetime:
        return self.note.wrote(self.said)

    @property
    def quoted(self) -> str:
        """The part of the sentence that says it, or the whole of it when that part does not name what it is about."""
        says = self.phrase in self.clause if self.phrase else self.kind == OFF and _OFF.search(self.clause)
        return self.clause.strip(" .,;:") if says and self.clause in self.said else self.said


@dataclass(frozen=True)
class Change:
    kind: str
    was: Fact
    now: Fact

    @property
    def key(self) -> str:
        return f"moved:{self.was.note.id}:{self.now.note.id}"


@dataclass
class _Book:
    """What the rules look up about the notes as a whole."""

    notes: list[Note]
    facts: dict[int, tuple[Fact, ...]] = field(default_factory=dict)
    proper: dict[str, bool] = field(default_factory=dict)

    def of(self, note: Note) -> tuple[Fact, ...]:
        if note.id not in self.facts:
            self.facts[note.id] = read(note)
        return self.facts[note.id]

    def names(self, note: Note) -> frozenset[str]:
        """The people, firms and products a note names: words written with a capital inside a sentence, and never without."""
        inside, opens = capitals(note.content)
        words = inside | {w for w in opens if self._is_name(w)}
        return frozenset(w for w in words if w not in _DAYS_AND_MONTHS and self._never_small(w))

    def _never_small(self, word: str) -> bool:
        if word not in self.proper:
            small = re.compile(rf"\b{re.escape(word)}\b")
            self.proper[word] = not any(word in n.content and small.search(n.content) for n in self.notes)
        return self.proper[word]

    def _is_name(self, word: str) -> bool:
        """Whether a word that opens a line is written with a capital inside a sentence somewhere else."""
        key = f"^{word}"
        if key not in self.proper:
            self.proper[key] = any(word in capitals(n.content)[0] for n in self.notes if word.capitalize() in n.content)
        return self.proper[key]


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
    return frozenset(w for w in study.content_stems(_MONEY.sub(" ", clause)) if w not in _ASIDE and not (w.isdigit() and len(w) < 3))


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


def _landed(phrase: str, at: datetime, clause: str, here: list) -> tuple[datetime, bool]:
    """The day a phrase means. "Pushed from 2 March to 9 March" is read as a range; said of a move, it lands on its last day."""
    until = next((last for words, _, last in here if words == phrase), None)
    if until and phrase.lower().startswith("from ") and _MOVED.search(clause.replace(phrase, " ")):
        return until, True
    return at, False


def _date(note: Note, place: int, sentence: str, clause: str, before: str, here: list) -> Fact | None:
    held = [(phrase, at) for phrase, at, _ in here if phrase in clause]
    away = [at for phrase, at in held if _AWAY.search(clause[: clause.find(phrase)])]
    stays = [(phrase, at) for phrase, at in held if at not in away]
    if not stays:
        return None
    phrase, first = stays[-1]
    at, ranged = _landed(phrase, first, clause, here)
    about, words = _named(clause, before, *(p for p, _, _ in here))
    moved = bool(_MOVED.search(clause) or (words != clause and _MOVED.search(words)))
    return Fact(note, DATE, about, words, sentence, place, at, phrase, moved, frozenset([*away, first] if ranged else away))


def _dates(note: Note, place: int, sentence: str) -> list[Fact]:
    here = [(phrase.strip(" .,;"), at, until) for phrase, at, until in note.dates if phrase.strip(" .,;") in sentence]
    if not here:
        return []
    out: list[Fact] = []
    for clause, before in _clauses(sentence):
        if fact := _date(note, place, sentence, clause, before, here):
            out.append(replace(fact, turn=sum(f.clause == fact.clause for f in out)))
    return out


def _money(found: re.Match) -> tuple[str, float, str]:
    amount = float(found.group("n").replace(",", "")) * (1000 if found.group("k") else 1)
    return found.group("c"), amount, (found.group("per") or "").lower()


def _amounts(note: Note, place: int, sentence: str) -> list[Fact]:
    out = []
    #: Over the whole sentence: "now £4,650, not £4,200" is two clauses.
    away = frozenset(_money(m) for m in _MONEY.finditer(sentence) if _AWAY.search(sentence[: m.start()]))
    for clause, before in _clauses(sentence):
        held = list(_MONEY.finditer(clause))
        if not held or _SPENT.search(clause):
            continue
        stays = [m for m in held if _money(m) not in away]
        #: Two figures side by side are a breakdown ("setup £1,200, plus £300 for photos").
        if len(stays) != 1:
            continue
        about, words = _named(clause, before, stays[0].group())
        out.append(Fact(note, AMOUNT, about, words, sentence, place, _money(stays[0]), stays[0].group().strip(), bool(_REPRICED.search(clause)), away))
    return out


def _picks(note: Note, place: int, sentence: str) -> list[Fact]:
    about = frozenset(w for m in _FOR.finditer(sentence) for w in _about(m.group("what")))
    for shape in _PICKS:
        if m := shape.search(sentence):
            return [Fact(note, PICK, about, sentence, sentence, place, m.group("v").lower(), m.group("v"), True, frozenset({m.group("x").lower()}))]
    m = _PICKED.search(sentence)
    return [Fact(note, PICK, about, sentence, sentence, place, m.group("v").lower(), m.group("v"))] if m else []


def _states(note: Note, place: int, sentence: str) -> list[Fact]:
    state = supersede._state(sentence.rstrip(".!?"))
    if state is None or _MONEY.search(sentence) or not _SINGLE.search(sentence[: sentence.find(state[1])]):
        return []
    return [Fact(note, STATE, state[0], sentence, sentence, place, state[1].lower(), state[1], bool(_RESTATED.search(sentence)))]


def _calls_off(note: Note, place: int, sentence: str) -> list[Fact]:
    out = []
    for clause, before in _clauses(sentence):
        if _OFF.search(clause):
            named = [(p.strip(" .,;"), at) for p, at, _ in note.dates if p.strip(" .,;") in clause]
            about, words = _named(clause, before, *(p for p, _ in named))
            out.append(Fact(note, OFF, about, words, sentence, place, named[0][1] if named else None, "", True))
    return out


@text_memo.lru(8192)
def read(note: Note) -> tuple[Fact, ...]:
    """What a note says that a later one could change, and what it changes itself."""
    out: list[Fact] = []
    for place, sentence in _sentences(note.content):
        off = _calls_off(note, place, sentence)
        out += off or [*_dates(note, place, sentence), *_amounts(note, place, sentence), *_picks(note, place, sentence), *_states(note, place, sentence)]
    return tuple(out)


#: Any of these words, or the note changes nothing and is not read for it.
_ANY_CHANGE = re.compile("|".join(p.pattern for p in (_MOVED, _REPRICED, _OFF, _RESTATED)) + r"|\b(?:not|rather than|over|switch\w*|dropped)\b", re.I)


@text_memo.lru(8192)
def _may_change(content: str) -> bool:
    return _ANY_CHANGE.search(content) is not None


def _follows(words: str, one: str, about: frozenset[str]) -> bool:
    """Whether a stem of `about` comes straight after `one`, with no stop between ("the Lisbon trip: flying out" is no compound)."""
    runs = (study.content_stems(run) for run in re.split(r"[:;,.()]", words))
    return any(first == one and after in about for run in runs for first, after in zip(run, run[1:], strict=False))


def _apart(was: Fact, now: Fact, names: list[set[str]]) -> bool:
    """Whether a number, an owner or a name says these are two things ("invoice 102", "Sam's call", "the Kiln site")."""
    numbers = [{w for w in f.about if w.isdigit()} for f in (was, now)]
    if all(numbers) and not numbers[0] & numbers[1]:
        return True
    owners = [supersede._owners(f.clause) for f in (was, now)]
    if all(owners) and owners[0] != owners[1]:
        return True
    return all(names) and not names[0] & names[1] and was.note.id != now.note.id


def _more_said(f: Fact, other: Fact, shared: frozenset[str], called: frozenset[str]) -> bool:
    """"Launch party" is not the launch, and a "soft launch" is one only where both notes speak of it."""
    extra = f.about - other.about - called - SAYS_NO_MORE
    if not extra:
        return False
    if any(_follows(f.clause, one, extra) for one in shared):
        return True
    told = set(study.content_stems(other.note.content))
    return any(_follows(f.clause, one, shared) and one not in told for one in extra)


def _one_thing(was: Fact, now: Fact, book: _Book) -> bool:
    """Whether both name the same thing in the same words."""
    if not was.about or not now.about:
        return False
    names = [book.names(f.note) - set(re.findall(r"\w+", f.phrase.lower())) for f in (was, now)]
    if _apart(was, now, names):
        return False
    called = frozenset(study.content_stems(" ".join(names[0] | names[1])))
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
    return was.turn == now.turn and (was.value in now.away or was.value.date() >= now.at.date()) and _one_thing(was, now, book)


def _restated(was: Fact, now: Fact, book: _Book) -> bool:
    alike = supersede._same(was.about, now.about) and supersede._kind(was.phrase) == supersede._kind(now.phrase)
    return alike and _one_thing(was, now, book)


def _called_off(was: Fact, now: Fact, book: _Book) -> bool:
    return was.value.date() >= now.at.date() and now.value in (None, was.value) and _one_thing(was, now, book)


_REPLACES = {DATE: _moved_day, AMOUNT: _repriced, PICK: _repicked, STATE: _restated}


def _replaces(was: Fact, now: Fact, book: _Book) -> bool:
    if now.kind == OFF:
        return was.kind == DATE and _called_off(was, now, book)
    return was.kind == now.kind and was.value != now.value and _REPLACES[now.kind](was, now, book)


def _later(now: Fact, was: Fact) -> bool:
    return (now.at, now.note.id, now.place) > (was.at, was.note.id, was.place)


def _could_name(now: Fact, lowered: list[tuple[Note, str]]) -> list[Note]:
    """The notes that hold a word of what the change is about; the rest are not read for it."""
    words = [w for w in now.about if len(w) > 2] or [str(x) for x in now.away if isinstance(x, str)]
    return [note for note, text in lowered if any(w in text for w in words)]


def changes(notes: list[Note]) -> list[Change]:
    """Every fact a later note (or a later line of its own) changed, each once, with the newest that did."""
    book = _Book(notes)
    turning = [f for n in notes if _may_change(n.content) for f in book.of(n) if f.changes]
    lowered = [(n, n.content.lower()) for n in notes]
    found: dict[tuple, Change] = {}
    for now in turning:
        for was in (f for note in _could_name(now, lowered) for f in book.of(note)):
            key = (was.note.id, was.place, was.kind, was.phrase)
            newest = key not in found or _later(now, found[key].now)
            if newest and was.kind != OFF and _later(now, was) and _replaces(was, now, book):
                found[key] = Change(now.kind, was, now)
    return sorted(found.values(), key=lambda c: (c.now.at, c.now.note.id, c.was.at))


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


def _notes(session: Session) -> list[Note]:
    """The notes a session may read, each with its dates and what it said before an edit; a saved web page is none of theirs."""
    dates: dict[int, list[tuple]] = {}
    for entry_id, phrase, at, until in rows.named_days(session):
        dates.setdefault(entry_id, []).append((phrase, at.replace(tzinfo=None), until and until.replace(tzinfo=None)))
    pages = rows.saved_pages(session)
    held = [row for row in rows.notes(session) if row.content and row.id not in pages]
    before = rows.versions(session, [row.id for row in held if row.edited_at])
    return [
        Note(row.id, row.content, _wall(row.created_at), tuple(dates.get(row.id, ())), tuple((said, _wall(at)) for said, at in before.get(row.id, ())))
        for row in held
    ]


def book(session: Session) -> _Book:
    """The notes a session may read with their facts and names, for a reader that joins two of them."""
    return _Book(_notes(session))


class Ledger:
    """Every change between the notes a session may read, looked up by either note."""

    def __init__(self, session: Session) -> None:
        self.changes = changes(_notes(session))
        self.of: dict[int, list[Change]] = {}
        for change in self.changes:
            for note_id in {change.was.note.id, change.now.note.id}:
                self.of.setdefault(note_id, []).append(change)
        #: "Pushed from 2 March to 9 March" was read as eight days: the one it landed on.
        self.landed = {(c.now.note.id, c.now.phrase): c.now.value for c in self.changes if c.kind == DATE and c.now.phrase.lower().startswith("from ")}
        self._days = {(c.was.note.id, c.was.value.date()): c for c in self.changes if c.kind in (DATE, OFF)}

    def moved_here(self, note_id: int, day: date, no: set[str]) -> list[int]:
        """The notes whose day this one moved to `day`: a reminder of theirs set for it is this day's too."""
        return [c.was.note.id for c in self.of.get(note_id, ()) if c.kind == DATE and c.now.note.id == note_id and c.now.value.date() == day and c.key not in no]

    def moved_day(self, note_id: int, day: date, no: set[str]) -> Change | None:
        """What a later line did to a day this note names: moved it, or called it off. `no`: the changes said not to be."""
        change = self._days.get((note_id, day))
        return None if change is None or change.key in no else change


_KEEP = 4
_LEDGERS = text_memo.Rows(_KEEP)


def ledger(session: Session) -> Ledger:
    """The changes as the notes stand, from memory while no note has changed. Read it, and change nothing in it."""
    seen = rows.notes_state(session)
    if seen is None:
        return Ledger(session)
    key = (*seen, str(config.loaded_user_now().tzinfo))
    return _LEDGERS.get(key) or _LEDGERS.put(key, Ledger(session))
