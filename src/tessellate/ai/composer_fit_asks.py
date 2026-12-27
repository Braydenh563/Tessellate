"""Two questions a note answers only once it is read against the ask: whether a
paper is in date for a trip, and what to keep away from a person."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_lists
from tessellate.core.calendar_words import MONTHS_LOWER

#: "14 May 2027", "6-12 July 2027", "late October 2027", "April 2028".
_DAY = re.compile(rf"\b(?:(?P<day>\d{{1,2}})(?:\s?-\s?\d{{1,2}})? |(?P<part>early|mid|late)[ -])?(?P<month>{'|'.join(MONTHS_LOWER)}) (?P<year>20\d\d)\b", re.I)
_IN_DATE = re.compile(
    r"^(?:is|will) (?:my|our|the) (?P<thing>passport|visa|driving licence|licence|travel card|railcard|insurance) (?:still )?(?:be )?"
    r"(?:ok|okay|valid|good|fine|in date)(?: enough)? (?:for|until) (?:the |my |our )?(?P<where>[a-z][a-z ]*?)(?: trip| holiday)?$")
_ENDS = re.compile(r"\b(?:expires?|expiry|runs? out|valid (?:un)?til)\b", re.I)
_KEEP_OFF = re.compile(
    r"^(?:is there )?(?:anything|something|what)(?: that)?(?: (?:i|we))?(?: (?:should|must))?(?: (?:i|we))?"
    r" (?:avoid (?:getting|giving|buying|cooking for|making for|serving)|not (?:get|give|buy|cook for|make for|serve)(?: for)?)"
    r" (?:for )?(?:my )?(?P<who>[a-z]+)\b")
_AGAINST = re.compile(r"\b(?:allerg(?:ic|y)|intoleran(?:t|ce)|can(?:'|\u2019)?t (?:stand|eat|have|drink)|cannot (?:stand|eat|have|drink)|hates?|dislikes?|does(?:n't|\u2019t| not) (?:like|eat|drink)|avoid)\b", re.I)


def _day(found: re.Match) -> date:
    day = int(found["day"] or {"early": 1, "mid": 11, "late": 21, None: 1}[(found["part"] or "").lower() or None])
    month = MONTHS_LOWER.index(found["month"].lower()) + 1
    try:
        return date(int(found["year"]), month, day)
    except ValueError:
        return date(int(found["year"]), month, 1)


def _say(out, line: str, view, sentence) -> None:  # noqa: ANN001
    out.lines.append(line)
    composer_lists._cite(out, view, sentence, line)  # noqa: SLF001


def _ends_of(last: str, views: list) -> list:
    """(note, sentence, the day) of every line that says when the thing runs out."""
    return [(v, s, d) for v in views for s in v.sentences
            if last in s.text.lower() and (mark := _ENDS.search(s.text)) and (d := _DAY.search(s.text, mark.end()))]


def _spare_said(thing: str, until: str, place: str, start: str, spare: int) -> str:
    """The verdict, by the days between the trip and the day it runs out."""
    if spare < 0:
        return f"No. Your {thing} runs out on {until}, before the {place} trip ({start})."
    if spare < 183:
        return f"Only just: your {thing} runs out on {until} and the trip is {start}. Many countries want six months left, so check what {place} asks."
    return f"Yes on the dates: your {thing} runs out on {until}, well after the {place} trip ({start})."


def _say_renewal(out, last: str, views: list) -> None:  # noqa: ANN001
    """What the notes say on renewing it, when they do."""
    renewal = next(((v, s) for v in views for s in v.sentences if re.search(r"\brenew", s.text, re.I) and last in f"{v.title} {s.text}".lower()), None)
    if renewal:
        _say(out, f"On renewing, your notes say: {renewal[1].text.strip()}", *renewal)


def _in_date(out, thing: str, where: str, views: list) -> bool:  # noqa: ANN001
    """The day it runs out against the day the trip starts, both as the notes give them."""
    last = thing.split()[-1]
    ends = _ends_of(last, views)
    named = [v for v in views if re.search(rf"\b{re.escape(where)}\b", " ".join([v.title or "", *(s.text for s in v.sentences)]), re.I)]
    trips = [(v, s, d) for v in named for s in v.sentences if not _ENDS.search(s.text) and (d := _DAY.search(s.text))]
    when = lambda d: d[0][0].lower() + d[0][1:] if d["part"] else d[0]  # noqa: E731  ("late October", mid-sentence)
    if not ends or not trips:
        return False
    view, sentence, until = ends[0]
    trip_view, trip_sentence, start = trips[0]
    spare = (_day(start) - _day(until)).days * -1
    line = _spare_said(thing, until[0], where.title(), when(start), spare)
    _say(out, line, view, sentence)
    composer_lists._cite(out, trip_view, trip_sentence, line)  # noqa: SLF001
    if spare < 183:
        _say_renewal(out, last, views)
    return True


def _keep_off(out, who: str, views: list) -> bool:  # noqa: ANN001
    """Every line about them that says what they can't have or don't like."""
    name = re.compile(rf"\b{re.escape(who)}\b", re.I)
    found = [(v, s) for v in views for s in v.sentences if _AGAINST.search(s.text) and (name.search(v.title or "") or name.search(s.text))]
    for view, sentence in found[:4]:
        _say(out, sentence.text.strip(), view, sentence)
    return bool(found)


def answer(out, flat: str, views: list) -> bool:  # noqa: ANN001
    if found := _IN_DATE.match(flat):
        return _in_date(out, found["thing"], found["where"], views)
    if found := _KEEP_OFF.match(re.sub(r"(should|must)n(?:'|\u2019)t\b", r"\1 not", flat)):
        return _keep_off(out, found["who"], views)
    return False
