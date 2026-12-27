"""The standing amounts of a sentence ("Netflix is 10.99 a month, Spotify 11.99, gym 32"): what each is for, and whether
it was given up.

One reader for the composer's money answers and the slot reader (`ask_slot`): the first took "Cancelled Disney, 7.99 a
month" for something still paid, the second gave Netflix's price for the gym's (hub review, 2026-12-27).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import date, datetime
from typing import NamedTuple

from tessellate.ai import recognise
from tessellate.core import calendar_words
from tessellate.core.lazyre import lazy_compile

PER = lazy_compile(r"\s*(?:/|(?:a|per|each|every)\s+)(?P<per>day|week|fortnight|month|quarter|year|time|session|visit|lesson|class)\b", re.I)
#: A period typed with the ask ("what do I spend on rent a month") is no part of the subject.
PERIOD_ASKED = lazy_compile(r"\b(?:(?:a|per|each|every) (?:day|week|fortnight|month|quarter|year)|daily|weekly|monthly|yearly|annually)\b", re.I)
#: The words between a thing and its amount: "Rent is about 300 a week".
FILLER = lazy_compile(r"\b(?:is|are|was|were|cost|costs|runs|about|around|roughly|approximately|approx|at|of|comes to|come to)\b|~", re.I)
#: The rest of a list is by the same period as its first.
_NEXT = lazy_compile(
    r"\s*(?:,|\band\b)\s*(?:and\s+)?(?P<name>[a-z][a-z'’+ -]{1,40}?)\s+(?P<sign>[$£€¥]?)(?P<n>\d{1,6}(?:\.\d{2})?)"
    r"(?P<own>\s*(?:/|(?:a|per)\s+)(?:day|week|month|year)\b)?(?=\s*(?:[,;.()\n]|\band\b|$))(?!\.\d)", re.I)
#: What makes a thing with a figure after it no priced name: "paid since 2019", "I am 34", "renews on 14", "walked 12".
_NO_NAME = lazy_compile(
    r"\b(?:i|i'm|we|he|she|it|am|is|are|was|were|be|since|on|in|at|by|until|till|for|of|from|to|about|over|under|age|aged|room|page|week|day"
    r"|chapter|no|number|\w{3,}ed|read|ran|did|got)\b", re.I)

#: Given up, in the past: "need to cancel Disney" still pays for it, and a price that "dropped to 7.99" is a price.
_GONE = (
    r"(?:cancell?ed|stopped(?! at\b)|ended(?! up\b)|quit|dropped(?! (?:to|by|from|off|in price)\b)|ditched|binned|axed|unsubscribed(?: from)?"
    r"|(?:got|gotten) (?:rid|out) of|(?:gave|given)(?: it| them)? up|no longer(?: \w+)?|used to(?: \w+)?|(?:do not|don['’]t)(?: \w+)?(?= [^,;]*\bany ?more\b))"
)
_GAVE_UP = lazy_compile(rf"\b{_GONE}(?=\W|$)", re.I)
#: Not done, or not yet: "nearly cancelled", "should have cancelled", "haven't dropped", "if I cancelled".
_NOT_DONE = lazy_compile(
    r"(?:\b(?:nearly|almost|not|never|to|might|may|should|could|would|will|must|if|when|once|before|about|of|considered)|n['’]t)"
    r"(?:\s+(?:have|has|had|be|been|just|quite|ever|even|yet|i|we|it|\w+ly))*\s*$", re.I)
_TAKEN_BACK = lazy_compile(
    r"\b(?:back (?:on|again|with)|(?:took|taken|got|gotten|signed|turned|switched|brought|have|had)(?: \w+)? (?:back|(?:up|on) again)"
    r"|re-?(?:joined|started|subscribed|newed|activated|instated)|(?:started|joined|subscribed)(?: it)? again|changed my mind|kept it|un-?cancell?ed)\b", re.I)
#: What stands right after an amount and ends it. "Cancelled the gym" after a comma names something else.
_AFTER = lazy_compile(
    rf"[\s,;:(–-]*(?:(?:but|now|and|since|then|until|which|i|we|has|have|was|been|just|already)\s+)*(?P<gone>{_GONE})"
    r"(?=\s+(?:it|this|that|them|in|on|at|last|from|since|now|then|already|yesterday|today)\b|\s*(?:$|[).;,]))[^,;.)]*\)?", re.I)
#: What a clause says is to be done with the thing, or how its price moved: no part of its name.
_NOT_NAME = lazy_compile(
    r"\s+renews?\b.*$|^.*\b(?:cancel(?:ling)?|stop(?:ping)?|drop(?:ping)?|quit(?:ting)?|get(?:ting)? rid of|giv(?:e|ing) up)\s+(?=\w)"
    r"|\s+(?:(?:has|have) )?(?:dropped|went (?:up|down)|gone (?:up|down)|rose|risen|fell|fallen|increased|used to (?:be|cost)|is now|now)(?: (?:to|at))?\s*$", re.I)
#: Taken up in the same breath as another was given up: "cancelled my old gym and joined PureGym" is still paid.
_TOOK_UP = lazy_compile(
    r"^(?:.*(?:,|\b(?:and|then|but)\b))?\s*(?:(?:then|i|we|have|has|just|now)\s+)*"
    r"(?:joined|signed up (?:to|for|with)|switched to|moved to|went (?:to|with)|subscribed to|took out|bought|started(?: with| at)?)\s+(?!(?:it|them|up|back|again)\b)(?=\w)", re.I)
#: "Newspaper: dropped Saturday delivery": a part of one thing was given up. "Subscriptions: cancelled Disney" heads a list.
_PART_OF = lazy_compile(rf"^[-*#\s]*(?P<whole>[\w &'’/-]*[^\Ws])\s*:\s*(?:i\s+|we\s+)?{_GONE}\s+(?!(?:it|this|that|them)\b)\w", re.I)
#: What a price became after what it was: "used to be £30 a month, now it is £36" gives the period once.
_NOW = lazy_compile(
    r"\s*[,;:(–-]*\s*(?:(?:but|and)\s+)?(?:it(?:['’]s| is)\s+)?now\s+(?:(?:it(?:['’]s| is)?|is|at|costs?|only)\s+)*(?P<sign>[$£€¥]?)(?P<n>\d{1,6}(?:\.\d{2})?)"
    r"(?=\s*(?:$|[,;.()\n]))(?!\.\d)", re.I)
#: "£30 a month for the gym": the thing after its amount, where nothing names one before.
_FOR = lazy_compile(r"\s+(?:for|on)\s+(?:(?:the|my|our)\s+)?(?P<name>[\w][\w &'’/-]*?)(?=\s*(?:$|[,;.()\n:]|\b(?:and|but|from|since|until|now)\b))", re.I)
_ONLY_POINTS = lazy_compile(r"(?:\b(?:it|that|this|which|they|then|now|at|for)(?:['’]s)?\b|\W)*", re.I)


class Amount(NamedTuple):
    """One standing amount: the words that say it, its figure and period, where it stands, the clause that names what it is
    for, that name, and whether the sentence says it was given up."""

    said: str
    sign: str
    value: float
    per: str
    start: int
    end: int
    clause: str
    name: str
    over: bool


def _given_up(said: str) -> re.Match[str] | None:
    """Where the words say a thing was given up and not taken back; None for "nearly cancelled it"."""
    done = [m for m in _GAVE_UP.finditer(said) if not _NOT_DONE.search(said[: m.start()])]
    return done[-1] if done and not _TAKEN_BACK.search(said[done[-1].end():]) else None


def _named(clause: str) -> str:
    """The thing a clause names: "Disney" of "nearly cancelled Disney"."""
    verb = list(_GAVE_UP.finditer(clause))
    said = clause[verb[-1].end():] if verb and clause[verb[-1].end():].strip() else clause
    return " ".join(FILLER.sub(" ", _NOT_NAME.sub("", said)).split()).strip(" :-,(")


def _clause(text: str, start: int) -> tuple[str, bool]:
    """(the clause that says what the amount at `start` is for, whether it is given up). "Rent is $300 a week and I earn
    $420 a week" is two clauses; one that names nothing ("Cancelled Disney, 7.99 a month", "..., it was 7.99") is of the
    thing named before it."""
    before = text[:start]
    own = re.split(r"[;,]|\.\.\.|…|\band\b", before)[-1]
    if not _ONLY_POINTS.fullmatch(FILLER.sub(" ", own)):
        return own, _given_up(own) is not None
    pieces = re.split(r"[;,]|\.\.\.|…", before)
    while len(pieces) > 1 and _ONLY_POINTS.fullmatch(FILLER.sub(" ", pieces[-1])):
        pointed = bool(re.search(r"\w", pieces.pop()))
        if pointed:
            #: "Cancelled Netflix in March, too dear, it was 10.99": "it" is what the sentence is about.
            pieces = pieces[:1]
    #: "Cancelled Disney, then took it back, 7.99": what was done with it is not its name.
    while len(pieces) > 1 and _TAKEN_BACK.search(pieces[-1]):
        pieces.pop()
    if took := _TOOK_UP.match(before):
        return before[took.end():], _given_up(before[took.end():]) is not None
    if part := _PART_OF.match(before):
        return part["whole"], False
    #: "Netflix used to be 8.99 a month, now 10.99": what it was is over, what it is now is not.
    if re.search(r"\bnow\b", own, re.I):
        return pieces[-1].partition(" used to ")[0], False
    #: "£30 a month for the gym": nothing comes before the amount.
    after = before.partition(pieces[-1])[2] if pieces[-1] else ""
    return pieces[-1], _given_up(",".join([pieces[-1], after])) is not None


def _tail(text: str, end: int) -> tuple[bool, int]:
    """(whether what follows an amount says it was given up, where a list goes on after that)."""
    said = _AFTER.match(text, end)
    if said is None or _NOT_DONE.search(text[end: said.start("gone")]):
        return False, end
    return not _TAKEN_BACK.search(text, said.end("gone")), said.end()


def _amount(text: str, figure: tuple[int, int, str, float], per: str, at: int | None = None) -> Amount:
    start, end, sign, value = figure
    clause, over = _clause(text, start)
    if not re.search(r"\w", clause) and (after := _FOR.match(text, end)):
        clause = after["name"]
    name = _named(clause)
    return Amount(text[start if at is None else at: end].strip(" ,"), sign, value, per, start, end, clause, name, over or _tail(text, end)[0])


def read(text: str, asked: Callable[[str], bool] | None = None) -> list[Amount]:
    """The standing amounts of a sentence, "$300 a week", "1,150 pounds a month" and "10.99 a month" alike, and the rest of
    a list that gives its period once. `asked`: whether a name is the thing asked about, whose figure is then a price
    however plain it is ("Netflix is 10.99 a month, gym 32")."""
    sums = [(m.at, m.end, m[2], m[1]) for m in recognise.measures(text) if m[0] == "money"]
    bare = [(at, end, "", value) for value, at, end in recognise.bare_prices(text) if not any(a <= at < e or a <= end <= e for a, e, *_ in sums)]
    found: list[Amount] = []
    figures = sorted(sums + bare)
    if asked is not None:
        taken = {f[0] for f in figures}
        figures = sorted(figures + [f for f in _whole(text, asked) if f[0] not in taken])
    for at, end, sign, value in figures:
        if per := PER.match(text, end):
            found.append(_amount(text, (at, per.end(), sign, value), per["per"].lower()))
            found += _listed(text, found[-1], asked) or _became(text, found[-1])
    return list({a.start: a for a in found}.values())


def _whole(text: str, asked: Callable[[str], bool]) -> list[tuple[int, int, str, float]]:
    """"Gym 32 a month": a whole figure with a period, of the thing asked about."""
    return [(m.start(), m.end(), "", float(m[0])) for m in re.finditer(r"(?<![\w.,$£€¥])\d{1,6}(?![\w.,]*\d)", text)
            if PER.match(text, m.end()) and asked(_named(_clause(text, m.start())[0]))]


def _became(text: str, was: Amount) -> list[Amount]:
    """£36 of "Water used to be £30 a month, now it is £36", by the period of what it was."""
    m = _NOW.match(text, was.end) if was.over else None
    if m is None or not (m["sign"] or not was.sign):
        return []
    return [_amount(text, (m.start("sign"), m.end(), m["sign"] or was.sign, float(m["n"])), was.per)]


def _next_name(m: re.Match[str], sure: bool, asked: Callable[[str], bool] | None) -> str:
    """What the next part of a list prices; "" when its figure is no price. A whole figure is one once the list has gone on
    to another (`sure`): "walked 12" after the first is none."""
    verb = _GAVE_UP.search(m["name"])
    name = m["name"][verb.end():] if verb else m["name"]
    if _NO_NAME.search(name) or PERIOD_ASKED.search(m["name"]):
        return ""
    priced = sure or verb or m["sign"] or m["own"] or "." in m["n"]
    return name if priced or asked is not None and asked(name) else ""


def _listed(text: str, first: Amount, asked: Callable[[str], bool] | None) -> list[Amount]:
    """What a list goes on to price by `first`'s period: each named, with `first`'s sign or, after a figure with none, none."""
    more: list[Amount] = []
    at = _tail(text, first.end)[1]
    while (m := _NEXT.match(text, at)) and (m["sign"] or not first.sign) and _next_name(m, bool(more), asked):
        per = PER.match(m["own"])["per"].lower() if m["own"] else first.per
        more.append(_amount(text, (m.start("sign"), m.end(), m["sign"] or first.sign, float(m["n"])), per, m.start("name")))
        at = _tail(text, m.end())[1]
    return more


#: "Insurance: car 45 a month, home 12 a month": what the list is of, said once before its parts.
_HEAD = re.compile(r"^[-*#\s]*(?P<head>[A-Za-z][\w &'’/-]{1,30}?)\s*:\s")
#: A price that moved: the newer words about the same thing take the older ones' place.
_MOVED = lazy_compile(r"\b(?:now|went (?:up|down)|gone (?:up|down)|rose|risen|fell|fallen|increased|decreased|raised|dropped to|put up)\b", re.I)
#: A price that will move: "broadband going up to 34 in September".
_COMING = lazy_compile(
    r"^[-*\s]*(?:(?:my|the|our)\s+)?(?P<name>[\w'’+ -]{2,40}?)(?:\s+(?:is|are))?\s+(?:going (?:up|down)|goes (?:up|down)|rising|increasing|dropping|changing"
    r"|will (?:go (?:up|down)|rise|increase|drop|fall|be))(?:\s+to)?\s+(?P<sign>[$£€¥]?)(?P<n>\d{1,6}(?:\.\d{2})?)\b(?P<rest>[^.;]*)", re.I)
#: The words after "cancelled" that are the thing's name, and no more: "cancelled the Disney trip" gives up no "Disney".
_IN_MONTH = re.compile(rf"\b(?:in|from|as of)\s+(?P<month>{calendar_words.MONTH_ALT_LOWER})\b", re.I)
_DROPPED = re.compile(
    r"\s+(?:(?:my|the|our)\s+)?(?P<name>[\w+'’ -]+?)(?:\s+(?:subscription|membership|contract|plan))?"
    r"(?=\s+(?:last|this|yesterday|today|in|on|at|from|because|as|since)\b|\s*(?:$|[,.;!)]))", re.I)


class Line(NamedTuple):
    """One sentence of a note, the day the note was written, and what the caller quotes it by."""

    written: date
    text: str
    ref: object = None
    #: The note's id: of two written the same day, the later note is the newer word.
    note: int = 0


class Found(NamedTuple):
    """One standing amount as a note says it, with the heading of its list ("" for none)."""

    line: Line
    amount: Amount
    head: str

    @property
    def name(self) -> str:
        """"car" of "Insurance: car"."""
        return self.amount.name.rpartition(":")[2].strip()


class Change(NamedTuple):
    """A price said to move: what to, when (the words and the day, "" and None when it gives none), and the line."""

    sign: str
    value: float
    day: date | None
    when: str
    line: Line


def cancels(text: str) -> bool:
    """Whether a note says something was cancelled: it holds no figure, and a sum of what is paid still has to read it."""
    return bool(re.search(r"\b(?:cancell?ed|unsubscribed|quit|stopped paying)\b", text, re.I)) and _given_up(text) is not None


def heading(text: str, amounts: list[Amount]) -> str:
    m = _HEAD.match(text)
    return m["head"] if m and amounts and amounts[0].start >= m.end() else ""


def found_in(line: Line, asked: Callable[[str], bool] | None = None) -> list[Found]:
    amounts = read(line.text, asked)
    head = heading(line.text, amounts)
    return [Found(line, a, head) for a in amounts]


def _dropped(lines: list[Line], words: Callable[[str], list[str]]) -> list[tuple[frozenset[str], date]]:
    """(the thing, the day) of each "cancelled Disney" the notes hold and do not take back."""
    out = []
    for line in lines:
        for verb in _GAVE_UP.finditer(line.text):
            name = _DROPPED.match(line.text, verb.end())
            if name and not _NOT_DONE.search(line.text[: verb.start()]) and not _TAKEN_BACK.search(line.text, verb.end()):
                out.append((_key(name["name"], words), line.written))
    return [(name, day) for name, day in out if name]


def _day_said(rest: str, written: date) -> tuple[date | None, str]:
    """The day "in September" or "from 1 September" comes to, read from the day the note was written, and those words."""
    morning = datetime.combine(written, datetime.min.time().replace(hour=9))
    for span in recognise.recognise(rest, now=morning):
        if span.rank == 0 and span.kind in ("date", "datetime"):
            day = span.value.date() if isinstance(span.value, datetime) else span.value
            return day, rest.strip()
    if m := _IN_MONTH.search(rest):
        month = calendar_words.MONTHS_LOWER.index(m["month"].lower()) + 1
        return date(written.year + (month <= written.month), month, 1), m.group()
    return None, rest.strip()


def _coming(lines: list[Line], words: Callable[[str], list[str]]) -> dict[frozenset[str], Change]:
    """The latest change each thing is said to be heading for."""
    out: dict[frozenset[str], Change] = {}
    for line in sorted(lines, key=lambda x: x.written):
        if m := _COMING.match(line.text):
            day, when = _day_said(m["rest"], line.written)
            out[_key(m["name"], words)] = Change(m["sign"], float(m["n"]), day, when, line)
    return out


#: Words that are no part of which thing it is: "gym membership" and "gym" are one price.
_KIND_OF = ("membership", "subscription", "plan", "fee")


def _key(name: str, words: Callable[[str], list[str]]) -> frozenset[str]:
    stems = frozenset(words(name))
    return stems - {w for kind in _KIND_OF for w in words(kind)} or stems


def _newer(line: Line) -> tuple[date, int]:
    return line.written, line.note


def _still(entry: Found, later: list[Found], gone: list, words: Callable[[str], list[str]]) -> bool:
    """Whether this is still the price: not given up since, and no later words move the same thing's."""
    name = _key(entry.name, words)
    if not name:
        return True
    if (name, True) in [(thing, day >= entry.line.written) for thing, day in gone]:
        return False
    return not any(_key(f.name, words) == name and _MOVED.search(f.amount.clause + f.amount.said) for f in later)


def dropped(lines: list[Line], asked: str, words: Callable[[str], list[str]]) -> Line | None:
    """The line that says the thing asked about was cancelled, and not taken back."""
    wanted = _key(asked, words)
    return next((line for line in lines if wanted and any(name == wanted for name, _ in _dropped([line], words))), None)


def settle(found: list[Found], lines: list[Line], words: Callable[[str], list[str]], today: date) -> list[tuple[Found, Change | None]]:
    """What is paid today of the amounts `found`, each with the change still to come. `lines` are every sentence that may
    say a thing was given up or will cost something else."""
    ordered = sorted(found, key=lambda f: _newer(f.line))
    gone, coming = _dropped(lines, words), _coming(lines, words)
    out = []
    for at, entry in enumerate(ordered):
        #: "going up to 34 a month in September" is the change itself, not a second price beside the one it moves.
        is_change = _COMING.match(entry.line.text) and any(_key(f.name, words) == _key(entry.name, words) for f in ordered[:at])
        if is_change or not _still(entry, ordered[at + 1:], gone, words):
            continue
        change = coming.get(_key(entry.name, words))
        if change and change.line.written < entry.line.written:
            change = None
        if change and change.day and change.day <= today:
            entry = Found(change.line, entry.amount._replace(value=change.value, sign=change.sign or entry.amount.sign), entry.head)
            change = None
        out.append((entry, change))
    return out


def moved(before: list[Found], after: list[tuple[Found, Change | None]]) -> bool:
    """Whether settling changed what the plain reading gave."""
    return len(before) != len(after) or any(change or entry not in before for entry, change in after)


def of_asked(found: list[Found], asked: list[str], words: Callable[[str], list[str]], same: Callable[[str, set[str]], bool]) -> list[Found]:
    """The entries the asked words pick: those naming a word of them, else all of a list whose heading does."""
    heads = [w for w in asked if any(same(w, set(words(f.head))) for f in found)]
    rest = [w for w in asked if w not in heads]
    if named := [f for f in found if any(same(w, set(words(f.name))) for w in rest or asked)]:
        return named
    return [f for f in found if any(same(w, set(words(f.head))) for w in heads)] if not rest else []
