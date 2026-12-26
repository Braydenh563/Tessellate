"""Time asked for by something in the person's own life, with no model: "what was I worried about around the time we
moved house", "what was I reading while I was in Lisbon", "how long after moving did I start at Halden".

People date things by what else was happening, and a notebook holds both halves: the note that says the move happened,
and the notes written round it. This finds the first, takes its day (a trip runs from its first day to its last), and
answers from the second, each day counted from the moment ("the day after", "day four").

Silence is the rule: what a question may date itself by, and what a note must say to date it, is `life_events`.
"""

from __future__ import annotations

import itertools
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

from tessellate.ai import life_events, realise, sentiment, study
from tessellate.core.lazyre import lazy_compile
from tessellate.entry import properties

_I = re.IGNORECASE
#: As many notes as one answer shows; the rest are counted.
SHOWN = 6
#: Notes of one thing further apart than this are not one occasion.
_APART = timedelta(days=21)
#: A trip's notes may be this many days apart.
_WITHIN_TRIP = timedelta(days=10)

#: --- the question ------------------------------------------------------------------------------------------------
#: What asks after the past. A thing still to be done, a count and a bare "when" have their own readers.
_PAST = lazy_compile(r"\b(?:was|were|did|had|been|wrote|written|happen(?:ed|ing)|notes?|entries|journal)\b", _I)
_NOT_THIS = lazy_compile(
    r"\b(?:should|will|would|need|must|can|could|do (?:i|we)|does|remind|gonna|going to|how (?:many|much|often|far|long)|what if|make|create|add|set|delete|write me|draft)\b"
    r"|^\W*(?:when|where|why|which day|what day|what date)\s+(?:did|was|were|is)\b", _I)
#: One end of a list, or all of it, is the records reader's: "the first note after I joined", "list the notes I wrote while".
_A_LIST = lazy_compile(r"\b(?:first|last|latest|newest|oldest|earliest|list|count|table|chart)\b", _I)
_UNITS = {"day": 1, "night": 1, "week": 7, "fortnight": 14, "month": 31}
#: One way each of naming a time by a thing; the first that reads wins. `x` is the thing.
_WAYS = (
    ("around", lazy_compile(r"\b(?:at |from )?(?:around|about|near) (?:the )?(?:same )?time (?:of |that |when |as )?(?P<x>.+)$", _I)),
    ("side", lazy_compile(r"\b(?:in |on |from )?the (?P<unit>day|night|week|fortnight|month) (?P<rel>before|after|of) (?P<x>.+)$", _I)),
    ("around", lazy_compile(r"\baround (?:when )?(?P<x>.+)$", _I)),
    ("side", lazy_compile(r"\b(?:just |right |shortly |straight |soon )?(?P<rel>before|after|since) (?P<x>.+)$", _I)),
    ("in", lazy_compile(r"\b(?:during|while|whilst|(?:on|from) (?=(?:the|our|my) .+ (?:trip|holiday|honeymoon|visit|break)\b)) ?(?P<x>.+)$", _I)),
    ("when", lazy_compile(r"\bwhen (?P<x>.+)$", _I)),
    ("place", lazy_compile(r"\bin (?P<x>[^\W\d_]+(?: [^\W\d_]+)?)$", _I)),
)
#: "When we moved, what was I worried about?": the time first, then the question.
_FRONTED = lazy_compile(r"^\W*(?P<time>(?:around|about|when|while|during|before|after|since|the (?:day|week|month)) [^,?]+),\s*(?P<ask>.+)$", _I)
_BETWEEN = lazy_compile(r"^\W*how long (?:was (?:it|there) |is it )?(?:between (?P<a>.+?) and (?P<b>.+)|(?P<rel>after|before) (?P<c>.+?) (?:did|was|were) (?P<d>.+))$", _I)
_WHERE = lazy_compile(r"^\W*where (?:was|were) (?:i|we) (?:when|while) (?P<x>.+)$", _I)

#: --- the notes ---------------------------------------------------------------------------------------------------
_WORD = lazy_compile(r"[^\W_]+(?:['’][^\W\d_]+)?")
_SMALL = frozenset(
    "a an the i we he she they it you me us my our his her their your its and or of in on at to from with by for up out was were is are am be been did do had have has "
    "got get went go going when while that this there then all first just time trip holiday honeymoon visit break weekend back day days last".split())
_HAPPENED = lazy_compile(r"\b(?:today|tonight|this (?:morning|afternoon|evening)|(?:first|last|moving) day|day one|[a-z]{2,}ed|went|came|left|got|ran|fell|won)\b", _I)
_ENDS = lazy_compile(r"\b(?:last day (?:in|at|of)|flew home|got (?:home|back)|home by|back home)\b", _I)
_BEGINS = lazy_compile(r"\b(?:day one|landed|arrived|first day (?:in|at|of)|checked in|flew (?:in|out|to))\b", _I)

_PERSONAL = lazy_compile(r"\b(?:i|we|my|our)\b", _I)

#: --- what was asked of it ----------------------------------------------------------------------------------------
_FEEL = lazy_compile(r"\b(?:feel(?:ing)?|felt|mood|how (?:was|were|have) (?:i|we)|happy|sad|worr(?:y|ied|ying)|anxious|stress(?:ed)?|afraid|scared|nervous|upset|angry|excited|proud)\b", _I)
_LOW = lazy_compile(r"\b(?:sad|worr\w+|anxious|stress\w*|afraid|scared|nervous|upset|angry)\b", _I)
_HIGH = lazy_compile(r"\b(?:happy|excited|proud)\b", _I)
_GLAD = lazy_compile(r"\b(?:happy|proud|excited|relieved)\b", _I)
#: "What was I reading": what filled those days, so an empty answer is one.
_DOING = lazy_compile(r"\bwhat (?:was|were) (?:i|we) \w+ing\b", _I)
#: Said of oneself in a note, whatever the lexicon makes of the rest of it.
_FELT = lazy_compile(r"\b(?:feel(?:ing)?|felt|worr(?:y|ied|ying)|frightened|scared|afraid|nervous|anxious|happy|sad|tired|lonely|proud|excited|angry|relieved|homesick|couldn['’]?t sleep)\b", _I)
_ASK_WORDS = frozenset(
    "what whats which who where how show find tell give list me any anything something thing things note notes entry entries journal write wrote written say said doing happen happened "
    "happening going on think thinking thought about like else up life happening busy have having so".split())


@dataclass(frozen=True)
class Moment:
    """A thing that happened: the note that says so, and its days."""

    note: dict
    name: str
    first: date
    last: date

    @property
    def link(self) -> str:
        return f"[{realise.link_words(self.name)}](#/notes/{self.note['id']})"


@dataclass(frozen=True)
class Answer:
    text: str
    rows: list[dict]
    #: Questions to press next, each one that these notes answer.
    next: tuple[str, ...] = ()


def _day(note: dict) -> date:
    return note["created_at"].date()


def _words(text: str) -> list[str]:
    said = (re.sub(r"['’]s$", "", w.lower()) for w in _WORD.findall(text))
    return [w for w in said if w and w not in _SMALL]


def _opening(note: dict) -> str:
    """A note's name and its first sentence: where it says what it is a note of."""
    text = note["content"].strip()
    lines = [line.lstrip("# ").strip() for line in text.splitlines() if line.strip()][:2]
    return " ".join(re.split(r"(?<=[.!?])\s", line, maxsplit=1)[0] for line in lines[: 2 if text.startswith("#") else 1])


def _name(note: dict) -> str:
    first = study.title_of(note["content"])
    return realise.cut_title(re.split(r"(?<=[^.])\.(?:\s|$)", first, maxsplit=1)[0], 60)


def moment(notes: list[dict], subject: str, *, personal: bool = False, away: bool = False) -> Moment | None:
    """The occasion `subject` names, or None: it is no life's event, no note says it happened, or it happens too often
    to be one. `personal` when the question asks about "I" or "we"; `away` when it says it is somewhere they went."""
    asked = life_events.thing(subject, personal=personal)
    if asked is None:
        return None
    if (away or asked.trip) and asked.words and (trip := _trip_to(notes, asked)):
        return trip
    said = [(got[0], got[1], n) for n in notes if (got := life_events.happened(n, asked))]
    days = _occasions([day for _, day, _ in said])
    if not days or len(days) > 2:
        return None  # nothing says it, or every week's run, which is no landmark
    now = [s for s in said if s[1] >= days[-1]]
    _, day, note = min(now, key=lambda s: (-s[0], s[1], s[2]["created_at"]))
    return Moment(note, _name(note), day, day)


def _occasions(days: list[date]) -> list[date]:
    """The first day of each occasion: days close together are one."""
    out: list[date] = []
    last = None
    for day in sorted(days):
        if last is None or day - last > _APART:
            out.append(day)
        last = day
    return out


def _holds(words: tuple[str, ...], note: dict) -> bool:
    return bool(words) and {*words} <= life_events.stems(f"{note['content']} {' '.join(note.get('tags') or ())}")


def _names_the_trip(note: dict, words: tuple[str, ...]) -> bool:
    """A note that names it as somewhere they are: not a packing list, a plan, a page read about it, or a look back."""
    return _holds(words, note) and not life_events.BOX.search(note["content"]) and life_events.sound(_opening(note))


def _trip_to(notes: list[dict], asked: life_events.Thing) -> Moment | None:
    """The one trip there; None for a place gone to again and again, or never."""
    ends = [n for n in notes if _holds(asked.words, n) and (life_events.is_ones_own_day(n, _BEGINS) or life_events.is_ones_own_day(n, _ENDS))]
    if not ends or len(_occasions([_day(n) for n in ends])) > 2:
        return None
    return _trip(notes, asked.words, max(ends, key=lambda n: n["created_at"]))


def _reach(named: list[dict], here: int) -> tuple[int, int]:
    """How far the run of notes goes either way: to a gap, a setting out or a coming home."""
    lo = hi = here
    while lo > 0 and _day(named[lo]) - _day(named[lo - 1]) <= _WITHIN_TRIP and not life_events.is_ones_own_day(named[lo], _BEGINS):
        lo -= 1
    while hi < len(named) - 1 and _day(named[hi + 1]) - _day(named[hi]) <= _WITHIN_TRIP and not life_events.is_ones_own_day(named[hi], _ENDS):
        hi += 1
    return lo, hi


def _trip(notes: list[dict], words: tuple[str, ...], at: dict) -> Moment | None:
    """The days a trip took: the run of notes that name it round `at`, from its first day to its last."""
    near = (n for n in notes if abs(_day(n) - _day(at)) <= timedelta(days=60))
    named = sorted((n for n in near if _names_the_trip(n, words)), key=lambda n: n["created_at"])
    if at not in named:
        return None
    lo, hi = _reach(named, named.index(at))
    if lo == hi or not (life_events.is_ones_own_day(named[lo], _BEGINS) or life_events.is_ones_own_day(named[hi], _ENDS)):
        return None
    said = _spelled(words, f"{study.title_of(named[lo]['content'])} {named[hi]['content']}")
    return Moment(named[lo], said or _name(named[lo]), _day(named[lo]), _day(named[hi]))


def _spelled(words: tuple[str, ...], text: str) -> str:
    """The trip's name as the notes write it, capital and all, or ""."""
    return next((w for w in _WORD.findall(text) if w[0].isupper() and life_events.stem(w.lower()) in words), "")


@dataclass(frozen=True)
class _Asked:
    main: str
    way: str
    rel: str
    unit: str
    thing: str

    @property
    def personal(self) -> bool:
        return bool(_PERSONAL.search(self.main))


def _read(question: str) -> _Asked | None:
    said = " ".join((question or "").split()).strip(" ?.!")
    if not said or len(said) > 200 or "?" in said:  # two questions are the turn's to split
        return None
    if (fronted := _FRONTED.match(said)) is not None:
        said = f"{fronted['ask']} {fronted['time']}"
    if not _PAST.search(said) or _NOT_THIS.search(said):
        return None
    for way, pattern in _WAYS:
        if (m := pattern.search(said)) is None:
            continue
        got = m.groupdict()
        main = said[: m.start()].strip()
        if main and _PAST.search(main) and not _A_LIST.search(main):
            return _Asked(main, way, (got.get("rel") or "").lower(), (got.get("unit") or "").lower(), m["x"])
        return None
    return None


def _window(asked: _Asked, found: Moment, today: date) -> tuple[date, date]:
    """The days asked for. "When" and "around" reach past a single day: what is written of it is mostly written after."""
    day = timedelta(days=1)
    one = found.first == found.last
    if asked.way == "side" and asked.rel == "of":
        return found.first - 3 * day, found.last + (_UNITS[asked.unit] // 2) * day
    if asked.way == "side":
        reach = (_UNITS[asked.unit] if asked.unit else 14) * day
        if asked.rel == "since":
            return found.first, today
        return (found.first - reach, found.first - day) if asked.rel == "before" else (found.last + day, found.last + reach)
    if asked.way == "around":
        return found.first - 7 * day, found.last + 10 * day
    return (found.first - day, found.last + 7 * day) if one else (found.first, found.last)


def _count_day(day: date, found: Moment) -> str:
    """A day said from the moment: "The day after", "Day four", "Three days before"."""
    if found.first <= day <= found.last:
        return "The same day" if found.first == found.last else f"Day {realise.count_word((day - found.first).days + 1)}"
    after = day > found.last
    gap = (day - found.last).days if after else (found.first - day).days
    side = "after" if after else "before"
    if gap == 1:
        return f"The day {side}"
    if gap < 14:
        return f"{realise.count_word(gap).capitalize()} days {side}"
    if gap < 60:
        return f"{realise.count_word(realise.weeks_gone(gap)).capitalize()} weeks {side}"
    return f"{realise.count_word(round(gap / 30.4)).capitalize()} months {side}"


def _said(note: dict) -> str:
    """The note's own words, short: under its title when it has one, whole sentences where they fit. Its links and
    marks are off: said back in an answer, a note's own address would be the app's link."""
    text = note["content"].strip()
    lines = [re.sub(r"^\s*(?:#+|[-*>](?: \[[ xX]\])?|\d+\.)\s*", "", line).strip() for line in text.splitlines() if line.strip()]
    lines = [realise.link_words(study.clean(line)) for line in lines]
    title = f"**{lines[0]}**. " if text.startswith("#") and len(lines) > 1 else ""
    body = " ".join(lines[1:] if title else lines)
    out = ""
    for sentence in re.split(r"(?<=[.!?])\s+", body):
        if out and len(out) + len(sentence) > 150:
            break
        out = f"{out} {sentence}".strip()
    return title + realise.cut_title(out, 180)


def _feeling(main: str, notes: list[dict]) -> list[dict]:
    low, high = bool(_LOW.search(main)), bool(_HIGH.search(main))

    def fits(note: dict) -> bool:
        band = sentiment.band(note["content"])
        said = bool(_FELT.search(note["content"]))
        glad = bool(_GLAD.search(note["content"])) and not _LOW.search(note["content"])
        return (said and band != "pos" and not glad) if low else (said and band != "neg") if high else said

    return [n for n in notes if fits(n)]


def _on_subject(main: str, notes: list[dict]) -> tuple[str, list[dict]]:
    """What the question asks of those days, and the notes that hold it: a feeling, a subject, or ("") all of them."""
    if _FEEL.search(main):
        return "how you felt", _feeling(main, notes)
    words = [w for w in _words(main) if w not in _ASK_WORDS]
    if not words:
        return "", notes
    stems = [life_events.stem(w) for w in words]

    def fits(note: dict) -> bool:
        held = {life_events.stem(w.lower()) for w in _WORD.findall(f"{note['content']} {note.get('category') or ''} {' '.join(note.get('tags') or ())}")}
        return all(s in held for s in stems)

    return " ".join(words), [n for n in notes if fits(n)]


def _telling(notes: list[dict], often: Counter) -> list[dict]:
    """The notes that say something of those days, oldest first: a line written week after week does not, and one with
    a sentence of its own says more than one with four words."""
    kept = [n for n in notes if often[n["content"].strip()] < 3 and not life_events.BOX.search(n["content"])] or notes
    best = sorted(kept, key=lambda n: (-min(len(n["content"]), 160), n["created_at"]))[:SHOWN]
    return sorted(best, key=lambda n: n["created_at"])


def _span(found: Moment, today: date) -> str:
    if found.first == found.last:
        return realise.say_day(found.first, today, weekday=False)
    last = realise.say_day(found.last, today, weekday=False)
    one_month = (found.first.month, found.first.year) == (found.last.month, found.last.year)
    first = str(found.first.day) if one_month else realise.say_day(found.first, today, weekday=False)
    return f"{first} to {last}" if last.startswith(str(found.last.day)) else f"{realise.say_day(found.first, today, weekday=False)} to {last}"


def _lines(notes: list[dict], found: Moment) -> list[str]:
    return [f"- [{_count_day(_day(note), found)}](#/notes/{note['id']}): {_said(note)}" for note in notes]


#: A shorter sentence ("It helps.") gets no mark in the answer.
_MARKED_WORDS = 4


def _rows(found: list[Moment], notes: list[dict]) -> list[dict]:
    kept = {n["id"]: n for n in [*(m.note for m in found), *notes]}
    return [{"note_id": i, "sentence": _marked(n) if n in notes else _opening(n)} for i, n in kept.items()]


def _marked(note: dict) -> str:
    """The last sentence shown that is long enough to be marked: under the first, the mark stood inside the person's line."""
    said = re.split(r"(?<=[.!?])\s+", _said(note))
    return next((one for one in reversed(said) if len(one.split()) >= _MARKED_WORDS), said[0])


def _gap(notes: list[dict], question: str, today: date) -> Answer | None:
    """"How long after moving did I start at Halden": two moments, and the days from one to the other. A question that
    has them the wrong way round is told so: "how long before moving" is no number when the move came first."""
    if (m := _BETWEEN.match(question.strip(" ?.!"))) is None:
        return None
    told = bool(_PERSONAL.search(question))
    first, second = moment(notes, m["a"] or m["c"], personal=told), moment(notes, m["b"] or m["d"], personal=told)
    if first is None or second is None or first.note["id"] == second.note["id"]:
        return None
    rows = _rows([first, second], [])
    if first.first == second.first and first.last == second.last:
        return Answer(f"**The same day**: {first.link} and {second.link} were both {_span(first, today)}.", rows)
    early, late = sorted((first, second), key=lambda x: x.first)
    days = (late.first - early.last).days
    if days <= 0:
        return None
    both = f"{early.link} was {_span(early, today)} and {late.link} {_span(late, today)}."
    if m["rel"] and (first is early) != (m["rel"].lower() == "after"):
        return Answer(f"It was the other way round: {second.link} came **{_long(days)} {'before' if second is early else 'after'}** {first.link}. {both}", rows)
    return Answer(f"**{_long(days)}**: {both}", rows)


def _long(days: int) -> str:
    said = f"{days} {'day' if days == 1 else 'days'}"
    if days >= 60:
        return f"{said}, about {realise.count_word(round(days / 30.4))} months"
    return f"{said}, about {realise.count_word(realise.weeks_gone(days))} weeks" if days >= 21 else said


def _where(notes: list[dict], question: str, today: date) -> Answer | None:
    """"Where was I when I read The Book of Disquiet": the trip that day fell in."""
    if (m := _WHERE.match(question.strip(" ?.!"))) is None or (found := moment(notes, m["x"], personal=True)) is None:
        return None
    near = [n for n in notes if abs(_day(n) - found.first) <= timedelta(days=30)
            and (life_events.is_ones_own_day(n, _BEGINS) or life_events.is_ones_own_day(n, _ENDS))]
    for note in near:
        for name in dict.fromkeys(re.findall(r"\b[A-Z][^\W\d_]{2,}", _opening(note))):
            trip = _trip(notes, (life_events.stem(name.lower()),), note)
            if trip and trip.name == name and trip.first <= found.first <= trip.last and trip.note["id"] != found.note["id"]:
                day = _count_day(found.first, trip).lower()
                return Answer(f"In **{trip.name}**: {found.link} is from {_span(found, today)}, {day} of {trip.link} ({_span(trip, today)}).", _rows([found, trip], []))
    return None


def _life(said: str, personal: bool) -> bool:
    return life_events.thing(said, personal=personal) is not None


def asks(question: str) -> bool:
    """Whether a question names a time by something in a life at all, so the notes are read only for one that does."""
    said = (question or "").strip(" ?.!")
    if (m := _BETWEEN.match(said)) is not None:
        told = bool(_PERSONAL.search(said))
        return _life(m["a"] or m["c"], told) and _life(m["b"] or m["d"], told)
    if (m := _WHERE.match(said)) is not None and _life(m["x"], True):
        return True
    asked = _read(question)
    return asked is not None and _life(asked.thing, asked.personal)


def _live(notes: list[dict]) -> list[dict]:
    """The notes there are to read, each without its properties block: "date: 2020" is not a sentence of it."""
    held = ({**n, "content": properties.strip(n["content"]).strip()} for n in notes if not n.get("archived") and not n.get("draft"))
    return [n for n in held if n["content"]]


def answer(notes: list[dict], question: str, now: datetime, plain: Callable[[str], bool] = lambda _x: False, *, chips: bool = True) -> Answer | None:
    """What the notes written round the moment say, or None. `plain` says a thing is a date on the calendar ("since
    March"), which the ordinary window reads."""
    if not asks(question):
        return None
    notes = _live(notes)
    today = now.date()
    if (exact := _gap(notes, question, today) or _where(notes, question, today)) is not None:
        return exact
    asked = _read(question)
    if asked is not None and _FEEL.search(asked.main) and not asked.personal:
        return None  # how somebody else felt is not in the writer's own feelings
    if asked is None or plain(asked.thing) or (found := moment(notes, asked.thing, personal=asked.personal, away=asked.way in ("in", "place"))) is None:
        return None
    if asked.way == "place" and found.first == found.last:
        return None  # "in" names a time only for somewhere they went and came back from
    got = _written_then(notes, asked, found, today)
    return replace(got, next=_next(notes, asked, found, now)) if got and chips else got


def _of_those_days(asked: _Asked) -> bool:
    """A doing belongs to the days themselves, so having none written is an answer. "What was the plan
    before Snowdon" does not: the plan may be written anywhere, so the search looks."""
    return asked.way != "place" and bool(_DOING.search(asked.main))


def _left_out(more: int) -> list[str]:
    return [f"\n{realise.count_word(more).capitalize()} more {'note' if more == 1 else 'notes'} from those days."] if more > 0 else []


def _with_the_day(held: list[dict], asked: _Asked, found: Moment) -> list[dict]:
    """The feelings of those days, with the moment's own note when it holds one: it says it best."""
    own = asked.rel not in ("before", "since") and _FELT.search(found.note["content"]) and found.note not in held
    return [found.note, *held] if own else held


def _written_then(notes: list[dict], asked: _Asked, found: Moment, today: date) -> Answer | None:
    """The notes of the days asked about, on what was asked of them, each by its day from the moment."""
    first, last = _window(asked, found, today)
    inside = [n for n in notes if first <= _day(n) <= last and (n["id"] != found.note["id"] or found.first < found.last)]
    if not inside:
        return None
    subject, held = _on_subject(asked.main, inside)
    if subject and not held and not _of_those_days(asked):
        return None  # a bank call nine days on is no answer to how it felt
    if subject == "how you felt":
        held = _with_the_day(held, asked, found)
    shown = _telling(held or inside, Counter(n["content"].strip() for n in notes))
    lead = f"{found.link} was {_span(found, today)}."
    if subject and not held:
        lead += f" Nothing you wrote then is about {subject}; this is what you did write."
    tail = _left_out(len(held or inside) - len(shown))
    return Answer("\n".join([lead, "", *_lines(shown, found), *tail]), _rows([found], shown))


def _next(notes: list[dict], asked: _Asked, found: Moment, now: datetime) -> tuple[str, ...]:
    """At most two questions on the same moment, each tried first: one with nothing to say is not offered."""
    asks = [f"How did I feel around {found.name}?"] * (not _FEEL.search(asked.main))
    asks += [f"What happened the week {side} {found.name}?" for side in ("after", "before") if side != asked.rel]
    good = (q for q in asks if (got := answer(notes, q, now, chips=False)) and f"notes/{found.note['id']})" in got.text and "Nothing you wrote" not in got.text)
    return tuple(itertools.islice(good, 2))


def offer(notes: list[dict], now: datetime, besides: str = "") -> str:
    """A question of this kind the notebook can answer, for a person who would not think to ask it: the last titled
    day that happened with enough else written round it, and not one `besides` names already; "" when there is none."""
    live = _live(notes)
    titled = [n for n in live if n["content"].lstrip().startswith("#") and _HAPPENED.search(n["content"]) and now.date() - _day(n) > _APART]
    for note in sorted(titled, key=lambda n: n["created_at"], reverse=True)[:12]:
        name = _name(note)
        question = f"What was going on around {name}?"
        if name.lower() in besides.lower():
            continue
        if len(name) <= 28 and "," not in name and not re.search(r"\d{4}", name) and (got := answer(live, question, now, chips=False)) and got.text.count("\n- ") >= 3:
            return question
    return ""
