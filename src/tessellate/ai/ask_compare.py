"""A comparison of two figures the notes hold: "is rent more than 2000", "which is cheaper, Netflix or Spotify", "is my blood pressure going down".

Each was answered with the line that holds the figures and no verdict, or with "general knowledge": nothing set
the two numbers side by side. Here the question is read into what is compared and which way; the figure said of
each side is read off the notes' sentences, and the answer gives the verdict with both figures and quotes the line.

A verdict is given only when the figures are of one kind (one currency or none, one unit, one period) and, for a
change over time, when the notes date both readings (a note that is one reading and no day was read the day it was written). Otherwise None: the turn goes on to the readers as before.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, datetime

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus, realise, recognise
from tessellate.core.request_words import ASK_LEAD

_END = r"[?.!\s]*$"
_MORE = r"more|higher|bigger|larger|greater|dearer|pricier|over|above|longer|heavier|more expensive"
_LESS = r"less|lower|smaller|fewer|cheaper|under|below|shorter|lighter|less expensive"
_THAN = re.compile(rf"{ASK_LEAD}(?:is|are|was|were|does|do|did)\s+(?P<what>.+?)\s+(?:cost(?:s|ing)?\s+)?(?P<way>more expensive|less expensive|{_MORE}|{_LESS})(?:\s+than)?\s+(?P<other>.+?){_END}", re.I)
_WHICH = re.compile(rf"{ASK_LEAD}(?:which|what)(?:\s+(?:one|\w+))??\s+(?:is|was|costs?|are)\s+(?:the\s+)?(?P<way>more expensive|less expensive|cheaper|cheapest|dearer|dearest|pricier|priciest|more|less|most expensive|least expensive|most|least)\s*[,:]?\s+(?:out of\s+|between\s+)?(?P<a>[^,?]+?),?\s+(?:or|and)\s+(?P<b>[^,?]+?){_END}", re.I)
_TREND = re.compile(rf"{ASK_LEAD}(?:is|are|has|have)\s+(?P<what>.+?)\s+(?:(?:been\s+)?(?:going|getting|gone|trending|coming|went|come|go)\s+)?(?P<way>up|down|higher|lower|rising|falling|dropping|dropped|risen|fallen|increasing|decreasing|increased|decreased){_END}", re.I)
_UPWARD = frozenset("up higher rising risen increasing increased".split())
_LOW = frozenset("less lower smaller fewer cheaper under below shorter lighter cheapest least".split())
_FIGURE = re.compile(r"(?<![\w./])(?:(?P<sign>[£$€¥])\s?)?(?P<n>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?:/(?P<n2>\d+(?:\.\d+)?))?(?![\w/])(?!\s?%)")
#: Measures and their one name: 30 minutes is neither more nor less than 5 km.
_UNITS = {alias: names.split()[0] for names in (
    "km kms kilometre kilometres kilometer kilometers", "mi mile miles", "m metre metres meter meters", "cm", "mm", "ft foot feet", "kg kgs kilo kilos", "g gram grams",
    "lb lbs", "oz ounce ounces", "st stone", "l litre litres liter liters", "ml", "sec secs second seconds", "min mins minute minutes", "h hr hrs hour hours",
    "day days", "week weeks", "month months", "year years", "page pages", "step steps", "people guests", "bpm", "mph", "kph", "c", "f", "gb", "mb", "point points", "°c", "°f") for alias in names.split()}
_UNIT = re.compile(r"\s?(?P<unit>°?[a-z]+)\b", re.I)
#: What makes a bare number a price: "budget: flights 312, apartment 940".
_COSTS = re.compile(r"\b(?:costs?|prices?|paid|pays?|budget|bills?|fees?|rent|subscriptions?|quotes?d?|spent|tickets?|charge[sd]?)\b|\d\.\d\d\b", re.I)
_CHEAP = frozenset("cheaper cheapest dearer dearest pricier priciest".split())
_PERIOD = re.compile(r"\b(?:a|an|per|each|every)\s+(day|week|fortnight|month|quarter|year)\b", re.I)


@dataclass(frozen=True)
class Figure:
    """A number as a note writes it: its shown text, its value (two for "122/79"), its currency and its period."""

    shown: str
    value: tuple[float, ...]
    sign: str
    per: str
    at: int
    unit: str = ""


def _unit(after: str) -> str:
    m = _UNIT.match(after)
    return _UNITS.get(m["unit"].lower(), "") if m else ""


def _figures(sentence: str) -> list[Figure]:
    per = _PERIOD.search(sentence)
    return [Figure(m.group().strip(), tuple(float(n.replace(",", "")) for n in (m["n"], m["n2"]) if n), m["sign"] or "", per[1].lower() if per else "", m.start(), _unit(sentence[m.end():]))
            for m in _FIGURE.finditer(sentence)]


def _like(a: Figure, b: Figure) -> bool:
    """One kind of figure: the same shape and measure, no two currencies, no two periods."""
    return len(a.value) == len(b.value) and a.unit == b.unit and not (a.sign and b.sign and a.sign != b.sign) and not (a.per and b.per and a.per != b.per)


def _bare(asked: Figure, said: Figure) -> Figure:
    """The figure asked with the note's measure when none was typed: "is the run longer than 5" is in the note's km."""
    return asked if asked.unit else replace(asked, unit=said.unit)


def _priced(way: str, one: tuple, two: tuple) -> bool:
    """"Cheaper" compares prices: a currency, a period, or a line that prices what it lists."""
    return not (way.lower().split()[0] in _CHEAP or "expensive" in way.lower()) or all(f.sign or f.per or (not f.unit and _COSTS.search(s)) for f, s, *_ in (one, two))


def _rows(session: Session, words: ask_claim.Words) -> list[tuple[int, str, tuple[str, ...], str]]:
    return [(note_id, content, title, s) for note_id, content, title, sentences in ask_claim.notes(session, words) for s in sentences]


def _holds(asked: list[str], said: set[str]) -> bool:
    return bool(asked) and all(ask_claim.same(w, said) for w in asked)


def _amounts(sentence: str, now: datetime) -> list[Figure]:
    """The sentence's figures that are not part of a date or a time ("due on the 1st", "at 10:00")."""
    dated = [(s.start, s.end) for s in recognise.recognise(sentence, now=now) if s.rank == 0 and s.kind in ("date", "time", "datetime", "range")]
    return [f for f in _figures(sentence) if not any(a <= f.at < b for a, b in dated)]


def _quoted(sentence: str) -> str:
    said = realise.shift_person(sentence).rstrip(".")
    return f"“{ask_focus.opening(said)}”"


def _whole(amounts: list[Figure], sentence: str, about: list[str], words: ask_claim.Words) -> list[Figure]:
    """The budget itself out of "spent $31,200 of $84,000", when the budget is what is asked about."""
    whole = [f for f in amounts if re.search(r"\bof\s*$", sentence[: f.at], re.I)]
    return whole if len(amounts) == 2 and len(whole) == 1 and set(words("budget")) & set(about) else amounts


def _than(m: re.Match, rows: list, now: datetime, words: ask_claim.Words):  # noqa: ANN202
    """"Is rent more than 2000": the one figure said of the thing, against the one asked."""
    asked = _figures(m["other"])
    if len(asked) != 1:
        return _sides(m["what"], m["other"], m["way"], rows, now, words, polar=True)
    about, found = words(m["what"]), []
    for note_id, content, title, sentence in rows:
        amounts = _whole(_amounts(sentence, now), sentence, about, words)
        if len(amounts) == 1 and _like(amounts[0], _bare(asked[0], amounts[0])) and _holds(about, set(words(sentence)) | set(title)):
            found.append((_holds(about, set(words(sentence))), amounts[0], sentence, note_id, content))
    found.sort(key=lambda row: not row[0])
    if not found or len({row[1].value for row in found if row[0] == found[0][0]}) > 1:
        return None
    _, figure, sentence, note_id, content = found[0]
    if figure.value == asked[0].value:
        verdict = f"No, it is exactly {figure.shown}"
    else:
        lower = figure.value < asked[0].value
        verdict = f"{'Yes' if lower == (m['way'].lower().split()[0] in _LOW) else 'No'}, it is {figure.shown}"
    return f"{verdict}: {_quoted(sentence)}, {ask_focus._cited(note_id, content)}.", note_id, " ".join(about)  # noqa: SLF001


def _beside(sentence: str, stems: list[str], others: list[str], now: datetime, words: ask_claim.Words) -> Figure | None:
    """The figure nearest after the name of one side, before the other side is named."""
    named = [w for w in re.finditer(r"[\w'’]+", sentence) if any(ask_claim.same(s, set(words(w.group()))) for s in stems)]
    if not named:
        return None
    end = named[-1].end()
    other = next((w.start() for w in re.finditer(r"[\w'’]+", sentence) if w.start() > end and any(ask_claim.same(s, set(words(w.group()))) for s in others)), len(sentence))
    after = [f for f in _amounts(sentence, now) if end <= f.at < other]
    return after[0] if after else None


def _held(stems: list[str], others: list[str], rows: list, now: datetime, words: ask_claim.Words) -> dict[int, tuple]:
    """The lines that give one side a figure, by their place in `rows`."""
    said = ((i, row, _beside(row[3], stems, others, now, words)) for i, row in enumerate(rows) if _holds(stems, set(words(row[3]))))
    return {i: (figure, sentence, note_id, content) for i, (note_id, content, _, sentence), figure in said if figure}


def _pair(found: list[dict[int, tuple]]) -> tuple[tuple, tuple] | None:
    """The two figures set side by side: of one line that gives both, else of the only line for each."""
    if both := sorted(set(found[0]) & set(found[1])):
        return found[0][both[0]], found[1][both[0]]
    if len(found[0]) == 1 and len(found[1]) == 1:
        return next(iter(found[0].values())), next(iter(found[1].values()))
    return None


def _sides(a: str, b: str, way: str, rows: list, now: datetime, words: ask_claim.Words, *, polar: bool = False):  # noqa: ANN202
    """"Which is cheaper, Netflix or Spotify": the figure beside each name, one line that gives both before two."""
    #: "The gym pass or the pool pass": what tells them apart is the name.
    shared = set(words(a)) & set(words(b))
    first, second = ([w for w in words(side) if w not in shared] for side in (a, b))
    named = [(a, first, second), (b, second, first)]
    if not first or not second:
        return None
    pair = _pair([_held(stems, others, rows, now, words) for _, stems, others in named])
    if pair is None:
        return None
    one, two = pair
    #: Two lines give two periods or none: "£12 a month" is not set against a bare 90.
    if not _like(one[0], two[0]) or not _priced(way, one, two) or (one[1] != two[1] and one[0].per != two[0].per):
        return None
    return _side_verdict(a, b, way, one, two, polar=polar), one[2], f"{a} {b}"


_BASE = {"cheapest": "cheaper", "dearest": "dearer", "priciest": "pricier", "most expensive": "more expensive", "least expensive": "less expensive", "most": "more", "least": "less"}


def _plural(name: str) -> bool:
    """"Lemons are cheaper", "Netflix is": only a lower-case common noun is read as more than one."""
    return name.islower() and re.search(r"[^su']s$", name) is not None


def _side_verdict(a: str, b: str, way: str, one: tuple, two: tuple, *, polar: bool) -> str:
    low = way.lower().split()[0] in _LOW
    cites = f"{_quoted(one[1])}, {ask_focus._cited(one[2], one[3])}"  # noqa: SLF001
    if two[2] != one[2] or two[1] != one[1]:
        cites += f", and {_quoted(two[1])}, {ask_focus._cited(two[2], two[3])}"  # noqa: SLF001
    if one[0].value == two[0].value:
        return f"{'No, they' if polar else 'They'} are the same, {one[0].shown}: {cites}."
    first = (one[0].value < two[0].value) == low
    if not polar:
        (name, held), (other, against) = ((a, one), (b, two)) if first else ((b, two), (a, one))
        said = _BASE.get(way.lower(), way.lower())
        return f"{ask_focus.opening(name)} {'are' if _plural(name) else 'is'} {said}: {held[0].shown} against {against[0].shown} for {other}. {cites[:1].upper() + cites[1:]}."
    return f"{'Yes' if first else 'No'}. {ask_focus.opening(a)} is {one[0].shown} and {b} is {two[0].shown}: {cites}."


#: "Rent goes up to $1,950 in January", written in December, is the January ahead.
_TO_COME = re.compile(r"\b(?:will|goes (?:up|down)|rises to|drops to|increases to)\b", re.I)


def _days(sentence: str, now: datetime, tense: str | None = None) -> list[tuple[int, date]]:
    """(where it is written, the day) of each date in a sentence, a range by its first day."""
    spans = [(s.start, s.value[0] if isinstance(s.value, tuple) else s.value) for s in recognise.recognise(sentence, now=now, tense=tense) if s.rank == 0 and s.kind in ("date", "range")]
    return [(at, d.date() if isinstance(d, datetime) else d) for at, d in spans if isinstance(d, date)]


def _dated(sentence: str, now: datetime, tense: str | None = None) -> list[tuple[date, Figure]]:
    """Each figure of a sentence with the day written beside it: "122/79 in December, was 128/82 in October", or the
    day before it where the sentence opens with one ("In October 128/82, in December 122/79")."""
    days, figures = _days(sentence, now, tense), _amounts(sentence, now)
    if not days or not figures:
        return []
    edges = [f.at for f in figures]
    first = min(at for at, _ in days) < edges[0]
    #: The stretch of the sentence each figure's day is written in: before it, or after it.
    spans = zip([-1, *edges], edges) if first else zip(edges, [*edges[1:], len(sentence)])
    found = [(next((d for at, d in days if a < at < b), None), f) for f, (a, b) in zip(figures, spans, strict=False)]
    return [(d, f) for d, f in found if d]


def _written(session: Session) -> dict[int, date]:
    from tessellate.repo import visible_notes

    return {row.id: row.created_at.date() for row in visible_notes.all_rows(session, boards=False) if row.created_at}


def _readings(rows: list, about: list[str], written: dict[int, date], now: datetime, words: ask_claim.Words) -> list[tuple]:
    """Each dated reading of the thing; "Blood pressure 122/79", a note that is one reading and no day, was read the day it was written."""
    found = []
    for note_id, content, title, sentence in rows:
        if not _holds(about, set(words(sentence)) | set(title)):
            continue
        ahead = note_id in written and _TO_COME.search(sentence)
        dated = _dated(sentence, datetime.combine(written[note_id], now.time()), "future") if ahead else _dated(sentence, now)
        if not dated and note_id in written and len(alone := _amounts(content, now)) == 1 and not _days(content, now):
            dated = [(written[note_id], figure) for figure in _amounts(sentence, now) if figure.value == alone[0].value]
        found += [(day, figure, sentence, note_id, content) for day, figure in dated]
    return found


def _trend(m: re.Match, session: Session, now: datetime, words: ask_claim.Words):  # noqa: ANN202
    """"Is my blood pressure going down": two dated readings of the thing, the older against the newer."""
    about = words(m["what"])
    found = _readings(_rows(session, words), about, _written(session), now, words)
    found.sort(key=lambda row: row[0])
    if len({row[0] for row in found}) < 2 or not all(_like(found[0][1], row[1]) for row in found):
        return None
    old, new = found[0], found[-1]
    moves = {(y > x) - (y < x) for x, y in zip(old[1].value, new[1].value, strict=True)}
    if len(moves) > 1:
        return None
    move, up = moves.pop(), m["way"].lower() in _UPWARD
    verdict = "No, it is unchanged" if move == 0 else "Yes" if (move > 0) == up else "No, it went up" if move > 0 else "No, it went down"
    text = f"{verdict}, from {old[1].shown} to {new[1].shown}: {_quoted(new[2])}, {ask_focus._cited(new[3], new[4])}"  # noqa: SLF001
    if old[2] != new[2]:
        text += f", and {_quoted(old[2])}, {ask_focus._cited(old[3], old[4])}"  # noqa: SLF001
    return f"{text}.", new[3], " ".join(about)


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> tuple[str, int, str] | None:
    """(the verdict and its figures, the note it quotes, what was compared), else None."""
    asked = " ".join((question or "").split())
    if m := _TREND.match(asked):
        return _trend(m, session, now, words)
    if m := _WHICH.match(asked):
        return _sides(m["a"], m["b"], m["way"], _rows(session, words), now, words)
    if m := _THAN.match(asked):
        return _than(m, _rows(session, words), now, words)
    return None
