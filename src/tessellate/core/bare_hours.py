"""Which half of the day a bare hour is in: "halloween party at 7" is the evening, "wake up at 6" the morning.

The one rule for every reader of a clock (`ai/recognise`, `entry/timewords`): an am or pm said, then the part of the
day said beside it, then what the sentence is about, then the plain guess (1 to 6 the afternoon, 7 to 11 the morning).
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta

from tessellate.core.lazyre import lazy_compile

_KIN = r"(?:mum|mom|mam|dad|nan|nana|gran|grandma|grandad|grandpa|granny|my \w+)"
#: What a sentence is about, the hours that says something of, and the half they are then in. The first that fits.
_ABOUT = (
    (lazy_compile(r"\b(?:wake(?: me)?(?: up)?|get(?:ting)? up|alarm|breakfast|sunrise|school run)\b"), range(1, 12), "am"),
    (lazy_compile(
        r"\b(?:supper|dinner|drinks|pub|quiz night|nightclub|disco|gigs?|concert|fireworks|bonfire|trick or treat(?:ing)?|bedtime|go to bed)\b"
    ), range(1, 12), "pm"),
    (lazy_compile(
        r"\b(?:party|parties|cinema|movies?|film|theatre|theater|opera|ballet|musical|date with|takeaway|babysit(?:ting|ter)?|sunset|choir|rehearsals?|band practice|book club)\b"
    ), range(1, 10), "pm"),
    (lazy_compile(rf"\b(?:call|ring|phone|facetime|skype) {_KIN}\b"), range(5, 8), "pm"),
    (lazy_compile(r"\b(?:hallowe'?en|guy fawkes|(?:new year'?s?|christmas|xmas) eve)\b"), range(5, 9), "pm"),
)
#: "Email the band about the gig at 9", "buy glasses before the party": a job done for the evening, not the evening.
_ERRAND = lazy_compile(r"\b(?:about|before|after|regarding|re)\b|\bfor (?:the|my|our|his|her|their|a)\b")
#: A thing of the working day: on Halloween it is still at nine in the morning.
_BY_DAY = lazy_compile(
    r"\b(?:dentist|doctor|gp|vet|hospital|clinic|appointment|meeting|interview|stand-?up|lecture|class|exam|school|work|church|deliver(?:y|ies)|flight|train)\b"
)
_CLAUSES = lazy_compile(r"\n|[.!?;]\s+(?=\S)")
#: A bare hour as it is written: no am or pm, no nought before it, not the 7 of "7 people" or of "7/8".
_BARE = lazy_compile(r"(?<![\d:./-])(?P<h>1[01]|[1-9])(?::[0-5]\d)?(?![\d:/%-]|\.\d|\s?[ap]\.?m\b|\s?o.?clock|\s?h(?:ou)?rs?\b)", re.I)
_LED = lazy_compile(r"(?:\b(?:at|by|around|about|from)|@)\s?\Z", re.I)

_SAID: ContextVar[str] = ContextVar("the sentence a clock is read in", default="")


@contextmanager
def heard_in(text: str):  # noqa: ANN201
    """The clocks read in this block are said in `text`; an outer sentence stays, since a part of it is read inside."""
    token = _SAID.set(_SAID.get() or text)
    try:
        yield
    finally:
        _SAID.reset(token)


def half_meant(text: str, hour: int) -> str | None:
    """"am" or "pm" for `hour` by what `text` is about, or None when it does not say. Two clocks in one sentence, or
    more than one sentence, are two things: neither is read by the other."""
    low = text.strip().lower().replace("\u2019", "'")
    if len(low) > 300 or _CLAUSES.search(low) or len([m for m in _BARE.finditer(low) if _LED.search(low[:m.start()])]) > 1:
        return None
    for n, (about, hours, half) in enumerate(_ABOUT):
        found = about.search(low)
        if found and hour in hours and not _ERRAND.search(low[:found.start()]) and not (n == len(_ABOUT) - 1 and _BY_DAY.search(low)):
            return half
    return None


def half_here(hour: int) -> str | None:
    """`half_meant` of the sentence being read."""
    return half_meant(_SAID.get(), hour)


def hour24(hour: int, meridiem: str | None, evening: bool = False) -> int:
    """The 24-hour hour of a clock. `meridiem` is "am", "pm", None, or "24" for one written with its nought ("05:30")."""
    if meridiem == "am":
        return 0 if hour == 12 else hour
    if meridiem == "pm" or (evening and hour < 12 and hour):
        return hour if hour == 12 else hour + 12
    if not 1 <= hour <= 11 or meridiem == "24":
        return hour
    half = half_here(hour)
    return hour + 12 if half == "pm" or (half is None and hour <= 6) else hour


_PART_SAID = lazy_compile(r"\b(?:morning|afternoon|evening|night|tonight)\b", re.I)
#: The morning said outright, in a clock's own words or beside it.
_MORNING = lazy_compile(r"\d\s?a\.?m\b|\bmorning\b|\b0\d[:.]|noon|midday|midnight", re.I)


def still_to_come(said: str, at: datetime, now: datetime) -> datetime:
    """`at`, moved to the evening when it is a guessed morning hour of today that has gone: "saturday at 7", said on
    a Saturday afternoon, is tonight. `at` as it is when the morning was said or the evening has gone too."""
    if at > now or at.date() != now.date() or not 1 <= at.hour <= 11 or _MORNING.search(said) or half_here(at.hour) == "am":
        return at
    later = at + timedelta(hours=12)
    return later if later > now else at


def other_half(text: str, spans: list[tuple[int, int]], hour: int) -> dict | None:
    """The one press that puts a guessed half right: where in `text` "am" or "pm" goes, and the words of the press
    ({"at", "add", "words"}), for the clock read as `hour` (24-hour) in one of `spans`. None when the half was said, no
    single bare hour is it, or the other half is the small hours (nobody means 3 in the morning by "at 3")."""
    if hour % 12 < 6 or _PART_SAID.search(text):
        return None
    bare = [m for start, end in spans for m in _BARE.finditer(text, start, end) if int(m["h"]) == hour % 12]
    led = [m for m in bare if _LED.search(text[:m.start()])] or bare
    places = {m.end() for m in led}
    if len(places) != 1:
        return None
    half = "am" if hour >= 12 else "pm"
    return {"at": places.pop(), "add": half, "words": f"{led[0].group()} {half}"}
