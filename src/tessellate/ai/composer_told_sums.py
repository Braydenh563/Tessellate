"""Sums told inside a story: the figures are picked out by what they measure, wherever in the telling they stand.

Each reader wants the quantities of one kind of problem (a rate, a time, a length, a price) in any order and among any
talk. A figure it has no place for, or one it needs and does not find, means no answer: a wrong total is worse than none.
"""

from __future__ import annotations

import datetime
import math
import re
from zoneinfo import ZoneInfo

from tessellate.ai import utilities
from tessellate.ai.composer_figures_words import say

_NUM = r"\d[\d,]*(?:\.\d+)?"
_COUNTS = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split()) if i > 1} | {"a couple of": "2"}


def _plain(question: str) -> str:
    low = " ".join(question.replace("’", "'").lower().split())
    return re.sub(rf"\b({'|'.join(_COUNTS)})\b", lambda m: _COUNTS[m[1]], low)


def _value(text: str) -> float:
    return float(text.replace(",", ""))


def _figures(low: str) -> int:
    return len(re.findall(r"\d[\d,]*(?:[.:]\d+)?", low))


def _sign(low: str) -> str:
    return next((s for s in "$£€" if s in low), "£" if re.search(r"\b(?:pounds?|quid|pence)\b", low) else "")


def _money(low: str, value: float) -> str:
    return f"{_sign(low)}{value:,.2f}" if _sign(low) else f"{value:,.2f}"


# --- pay with extra hours at another rate -------------------------------------------------------------

_HOURLY = re.compile(rf"[$£€]?\s?({_NUM})(?: (?:pounds|dollars|euros|quid))? (?:an|a|per|each) (?:hour|hr)\b")
_HOURS = re.compile(rf"\b({_NUM}) (?:(?:more |extra )?(?:hours?|hrs?)|more|extra)\b")
_MULTIPLIERS = (("time and a half", 1.5), ("time and a quarter", 1.25), ("double time", 2.0), ("triple time", 3.0), ("double pay", 2.0))


def _overtime(low: str, _today: datetime.date) -> str | None:
    rate, hours = _HOURLY.search(low), list(_HOURS.finditer(low))
    extra = next(((name, times) for name, times in _MULTIPLIERS if name in low), None)
    if not rate or not extra or len(hours) != 2 or _figures(low) != 3:
        return None
    if not re.search(r"\b(?:pay|paid|earn\w*|tax|total|get\w*|come to|wages?|much|whats|what's|make)\b", low):
        return None
    name, times = extra
    at = low.find(name)
    over = max((h for h in hours if h.start() < at), key=lambda h: h.start(), default=hours[-1])
    normal = next(h for h in hours if h is not over)
    base, usual, more = _value(rate[1]), _value(normal[1]), _value(over[1])
    first, second = base * usual, base * times * more
    return (f"**{_money(low, first + second)}** before tax.\n\n- {say(usual)} hours × {_money(low, base)} = {_money(low, first)}\n"
            f"- {say(more)} hours × {_money(low, base * times)} ({name}) = {_money(low, second)}")


# --- saving up for something ---------------------------------------------------------------------------

_PRICE = re.compile(rf"\b(?:costs?|price[ds]? (?:at|is)|is priced at|need(?:s)?|save up|saving up for .*?|target (?:of|is))\b[^$£€\d.]{{0,30}}[$£€]?\s?({_NUM})")
_HELD = re.compile(rf"\b(?:has|have|had|got|i've|ive|she's|he's|we've|saved|put by|already)\b[^$£€\d.]{{0,20}}[$£€]?\s?({_NUM})(?!\s?(?:a|per|each|every)\b)(?:(?: \w+)? (?:already|saved|so far|put by|in the (?:bank|jar)))?")
_EVERY = re.compile(rf"[$£€]?\s?({_NUM})(?: (?:pounds|dollars|euros|quid))? (?:a|per|each|every) (week|month|fortnight|day)\b")


def _saving(low: str, _today: datetime.date) -> str | None:
    rate, price = _EVERY.search(low), _PRICE.search(low)
    asked = re.search(r"\bhow (?:many (week|month|fortnight|day)s?|long)\b|\bwhen (?:can|will)\b", low)
    if not rate or not price or not asked or price.start(1) == rate.start(1) or (asked[1] and asked[1] != rate[2]):
        return None
    taken = {price.start(1), rate.start(1)}
    held = next((m for m in _HELD.finditer(low) if m.start(1) not in taken), None)
    if _figures(low) != (3 if held else 2):
        return None
    goal, have, put = _value(price[1]), _value(held[1]) if held else 0.0, _value(rate[1])
    return _saved_by(low, rate[2], goal, have, put) if put and goal > have else None


def _saved_by(low: str, every: str, goal: float, have: float, put: float) -> str:
    short = goal - have
    times = math.ceil(short / put - 1e-9)
    unit = f"{every}{'' if times == 1 else 's'}"
    lead = f"{_money(low, goal)} − {_money(low, have)} = {_money(low, short)} still to find. " if have else ""
    before = f"{times - 1} {every}s only makes {_money(low, (times - 1) * put)}, so it takes {times}." if times > 1 and short % put else f"{_money(low, short)} ÷ {_money(low, put)} = {say(short / put)}."
    return f"**{times} {unit}**. {lead}{before}".replace(".00", "")


# --- a journey with stops -------------------------------------------------------------------------------

_HHMM = re.compile(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b")
_MINUTES = re.compile(rf"\b({_NUM})[ -]?(?:minutes?|mins?)\b")


def _lasted(minutes: float) -> str:
    hours, rest = divmod(round(minutes), 60)
    said = [f"{hours} hour{'' if hours == 1 else 's'}"] if hours else []
    return " ".join([*said, *([f"{rest} minute{'' if rest == 1 else 's'}"] if rest or not hours else [])])


def _moving_time(low: str, _today: datetime.date) -> str | None:
    clocks, stops = list(_HHMM.finditer(low)), list(_MINUTES.finditer(low))
    if len(clocks) != 2 or not stops or not re.search(r"\bhow (?:long|much time)\b", low) or not re.search(r"\b(?:stops?|stopped|sits?|waits?|delay\w*|held|break|standing|stationary)\b", low):
        return None
    if _figures(low) != 2 + len(stops):
        return None
    start, end = (int(c[1]) * 60 + int(c[2]) for c in clocks)
    whole, still = (end - start) % 1440, sum(_value(s[1]) for s in stops)
    if still >= whole:
        return None
    return f"**{_lasted(whole - still)}** moving. The trip takes {_lasted(whole)} from {clocks[0][0]} to {clocks[1][0]}, less {_lasted(still)} stopped."


# --- paint for a room ------------------------------------------------------------------------------------

_ROOM = re.compile(rf"\b({_NUM}) ?m(?:etres?|eters?)? (?:by|x) ({_NUM}) ?m?(?:etres?|eters?)?\b")
_HIGH = re.compile(rf"\b({_NUM}) ?m(?:etres?|eters?)? (?:high|tall)\b|\b(?:height|ceilings?)(?: is| of| are|:)? ({_NUM}) ?m\b")
_SPREAD = re.compile(rf"\b({_NUM}) ?(?:square (?:metres?|meters?)|sq ?m|m2|m²) (?:per|a|to the|each) (?:litre|liter|l)\b")
_AREA = re.compile(rf"\b({_NUM}) ?(?:square (?:metres?|meters?)|sq ?m|m2|m²)\b(?! (?:per|a|to the|each) )")
_COATS = re.compile(rf"\b({_NUM}) coats?\b")


def _paint(low: str, _today: datetime.date) -> str | None:
    room, high, spread = _ROOM.search(low), _HIGH.search(low), _SPREAD.search(low)
    if not (room and high and spread) or not re.search(r"\bpaint\w*\b", low) or not re.search(r"\b(?:litres?|liters?|tins?|how much)\b", low):
        return None
    coats, gaps = _COATS.search(low), list(_AREA.finditer(low))
    if len(re.findall(r"\b(?:doors?|windows?)\b", low)) != len(gaps) or _figures(low) != 4 + len(gaps) + bool(coats):
        return None
    wide, deep, tall = _value(room[1]), _value(room[2]), _value(high[1] or high[2])
    off = sum(_value(g[1]) for g in gaps)
    lid = wide * deep if re.search(r"\b(?:and|plus|including) the ceiling\b", low) else 0.0
    return _painted((wide, deep, tall), off, lid, _value(coats[1]) if coats else 1.0, _value(spread[1]))


def _painted(sides: tuple, off: float, lid: float, times: float, covers: float) -> str | None:
    wide, deep, tall = sides
    walls = 2 * (wide + deep) * tall
    area = walls - off + lid
    if area <= 0 or not covers:
        return None
    lines = [f"- Walls: 2 × ({say(wide)} + {say(deep)}) × {say(tall)} = {say(walls)} m²",
             f"- Less doors and windows: {say(off)} m²" if off else "", f"- Plus the ceiling: {say(lid)} m²" if lid else "",
             f"- {say(times)} coat{'' if times == 1 else 's'}: {say(area * times)} m², at {say(covers)} m² a litre"]
    working = "\n".join(line for line in lines if line)
    return f"**About {area * times / covers:.1f} litres**, so buy a little more than that.\n\n{working}"


# --- fuel for a drive --------------------------------------------------------------------------------------

_MPG = re.compile(rf"\b({_NUM}) ?(?:mpg|miles (?:per|to the|a) gallon)\b")
_A_LITRE = re.compile(rf"(?:[$£€]\s?({_NUM})|({_NUM}) ?(?:p|pence)\b)(?: (?:a|per) | ?/ ?)(?:litre|liter|l)\b")
_MILES = re.compile(rf"\b({_NUM}) ?miles?\b(?! (?:per|to the|a) )")


def _drive(low: str, _today: datetime.date) -> str | None:
    mpg, price, far = _MPG.search(low), _A_LITRE.search(low), _MILES.findall(low)
    if not (mpg and price and len(far) == 1) or _figures(low) != 3 or not re.search(r"\bcost\b|\bhow much\b|\bspend\b|\bprice\b", low):
        return None
    american = bool(re.search(r"\bus\b|\bamerican\b|\$", low)) and "(uk)" not in low
    gallon = utilities.UNITS["us gallon" if american else "uk gallon"][1] / utilities.UNITS["litre"][1]
    there_back = bool(re.search(r"\bthere and back\b|\bround trip\b|\breturn (?:trip|journey)\b|\beach way\b|\band back\b|\bboth ways\b", low))
    miles = _value(far[0]) * (2 if there_back else 1)
    per = _value(price[1]) if price[1] else _value(price[2]) / 100
    if not _value(mpg[1]):
        return None
    gallons = miles / _value(mpg[1])
    litres = gallons * gallon
    sign = _sign(low) or "£"
    round_trip = f" ({say(_value(far[0]))} each way)" if there_back else ""
    return (f"**About {sign}{litres * per:,.2f}**{' there and back' if there_back else ''}.\n\n- {say(miles)} miles{round_trip} ÷ {say(_value(mpg[1]))} mpg = "
            f"{gallons:.2f} {'US' if american else 'UK'} gallons\n- that is {litres:.2f} litres × {sign}{per:.2f} = {sign}{litres * per:,.2f}")


# --- a running pace as a speed ---------------------------------------------------------------------------------

_PACE = re.compile(r"\b(\d{1,2})(?::([0-5]\d))?[ -]?(?:minutes?|mins?|min)?[ -]?(?:a |per |/ ?)?(mile|km|kilometre|kilometer)\b")


def _treadmill(low: str, _today: datetime.date) -> str | None:
    pace = _PACE.search(low)
    if not pace or not re.search(r"\bspeed\b|km/?h\b|\bmph\b|\btreadmill\b|\bhow fast\b", low) or not (pace[2] or re.search(r"min", pace[0])):
        return None
    if _figures(low) != 1:
        return None
    minutes = int(pace[1]) + int(pace[2] or 0) / 60
    if not 2 <= minutes <= 30:
        return None
    speed = 60 / minutes
    kmh = speed * (1.609344 if pace[3] == "mile" else 1)
    mph = kmh / 1.609344
    first = f"{kmh:.1f} km/h" if "mph" not in low or "km" in low else f"{mph:.1f} mph"
    working = f"60 ÷ {say(round(minutes, 2))} = {speed:.2f} {'miles' if pace[3] == 'mile' else 'km'} an hour"
    return f"**Set it to about {first}**. {working}{f', and × 1.609 = {kmh:.1f} km/h' if pace[3] == 'mile' else ''} ({mph:.1f} mph)."


# --- the time somewhere else on a given day ----------------------------------------------------------------------

_AT = re.compile(r"\b(?:([01]?\d|2[0-3])(?:[:.]([0-5]\d))? ?(am|pm)\b|([01]?\d|2[0-3])[:.]([0-5]\d)\b|(noon|midday|midnight)\b)")
_MONTHS = "january february march april may june july august september october november december".split()
_DATED = re.compile(rf"\b(?:(\d{{1,2}})(?:st|nd|rd|th)? (?:of )?({'|'.join(_MONTHS)})|({'|'.join(_MONTHS)}) (\d{{1,2}})(?:st|nd|rd|th)?\b)")


def _places(low: str) -> list[tuple[int, str, str]]:
    """(where, name, zone) for each city or country named, the longest name first where they overlap."""
    words = list(re.finditer(r"[a-z]+(?:'[a-z]+)?", low))
    found, used = [], set()
    for size in (3, 2, 1):
        for at in range(len(words) - size + 1):
            if used & set(range(at, at + size)):
                continue
            name = " ".join(w[0] for w in words[at:at + size])
            zone = utilities.PLACE_ZONES.get(name) or utilities._zone_cities().get(name)
            if zone and name not in ("wa", "us", "call", "male", "of", "on", "in"):
                found.append((words[at].start(), name, zone))
                used |= set(range(at, at + size))
    return sorted(found)


def _time_said(found: re.Match) -> tuple[int, int]:
    if found[6]:
        return (0 if found[6] == "midnight" else 12), 0
    if found[3]:
        return int(found[1]) % 12 + (12 if found[3] == "pm" else 0), int(found[2] or 0)
    return int(found[4]), int(found[5])


def _day_said(found: re.Match, today: datetime.date) -> datetime.date | None:
    """The day named, in the year it next comes; None for a day no month has."""
    try:
        day = datetime.date(today.year, _MONTHS.index(found[2] or found[3]) + 1, int(found[1] or found[4]))
    except ValueError:
        return None
    return day.replace(year=today.year + 1) if day < today else day


def _abroad(low: str, today: datetime.date) -> str | None:
    at, places = _AT.search(low), _places(low)
    if not at or len(places) != 2 or not re.search(r"\bwhat (?:time|is that)\b|\bwhat'?s that\b|\bwhen (?:is|will|should)\b|\btime (?:is|will) (?:it|that)\b", low):
        return None
    dated = _DATED.search(low)
    if not dated:  # the plain clock question is the calculator's, which reads it whole
        return None
        return None
    day = _day_said(dated, today)
    if day is None:
        return None
    #: The place said with the time is where it is that time: "3pm London time", "3pm in London".
    home = next((p for p in places if re.match(r"\W*(?:in |uk )?" + re.escape(p[1]), low[at.end():])), places[0])
    away = next(p for p in places if p is not home)
    start = datetime.datetime(day.year, day.month, day.day, *_time_said(at), tzinfo=ZoneInfo(home[2]))
    return _there_said(start, home, away)


def _there_said(start: datetime.datetime, home: tuple, away: tuple) -> str:
    there = start.astimezone(ZoneInfo(away[2]))
    gap = (there.utcoffset() - start.utcoffset()).total_seconds() / 3600
    spoken = f"{(there.hour - 1) % 12 + 1}:{there.minute:02d} {'am' if there.hour < 12 else 'pm'}"
    when = f" on {there.day} {there:%B}"
    ahead = f"{say(abs(gap))} hours {'ahead of' if gap > 0 else 'behind'}" if gap else "on the same time as"
    return (f"**{spoken}{when}** in {away[1].title()}. That is {there:%H:%M} there when it is "
            f"{start:%H:%M} in {home[1].title()}; {away[1].title()} is {ahead} {home[1].title()} on that date.")


# --- when to start so it is all ready at once --------------------------------------------------------------------

_DUE = re.compile(r"\b(?:table|serve[ds]?|serving|eat(?:ing)?|dinner|lunch|tea|supper|ready|food)\b[^.?!]{0,30}?\b(?:at|by|for) (\d{1,2})(?:[:.]([0-5]\d))? ?(am|pm)?\b")
_SPAN = r"(?:(\d+(?:\.\d+)?) ?(?:hours?|hrs?|h)\b(?: (?:and )?(\d+)(?: ?(?:minutes?|mins?))?\b)?|(\d+) ?(?:minutes?|mins?)\b)"
_COOKS = re.compile(rf"\b(?:the )?([a-z]+) (?:takes?|needs?|wants?|will take) (?:about )?{_SPAN}(?:,? (?:plus|and(?: then)?|then|with) {_SPAN} (?:of )?(?:rest\w*|to rest|standing))?")


def _length(hours: str | None, more: str | None, minutes: str | None) -> int:
    return round(float(hours or 0) * 60) + int(more or 0) + int(minutes or 0)


def _clock(minutes: int, halves: bool) -> str:
    hour, rest = divmod(minutes % 1440, 60)
    return f"{(hour - 1) % 12 + 1}:{rest:02d} {'am' if hour < 12 else 'pm'}" if halves else f"{hour:02d}:{rest:02d}"


def _served_at(due: re.Match, low: str) -> int:
    hour = int(due[1])
    evening = due[3] == "pm" or (not due[3] and hour < 11 and re.search(r"\b(?:dinner|tea|supper)\b", low))
    return (hour % 12 + 12 if evening else hour) * 60 + int(due[2] or 0)


def _dinner(low: str, _today: datetime.date) -> str | None:
    due, items = _DUE.search(low), list(_COOKS.finditer(low))
    if not due or not items or not re.search(r"\bwhen\b|\bwhat time\b", low):
        return None
    if _figures(low) != _figures(due[0]) + sum(_figures(i[0]) for i in items):
        return None
    serve = _served_at(due, low)
    rows = []
    for item in items:
        cook, rest = _length(*item.group(2, 3, 4)), _length(*item.group(5, 6, 7))
        start = serve - cook - rest
        out = f", out at {_clock(start + cook, True)} and rest until {_clock(serve, True)}" if rest else ""
        rows.append((start, f"- {item[1].capitalize()}: in at **{_clock(start, True)}**{out}"))
    lines = "\n".join(line for _, line in sorted(rows))
    return f"To eat at {_clock(serve, True)}:\n\n{lines}\n\nAllow time before {_clock(min(rows)[0], True)} to heat the oven and get things ready."


# --- how many of one time in another ----------------------------------------------------------------------------

_SECONDS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400, "week": 604800}
_HOW_MANY = re.compile(r"\bhow many (second|minute|hour|day|week)s? (?:are (?:there )?)?in (?:a|an|one) (leap year|year|decade|century|month of 30 days|fortnight|week|day)\b")


def _calendar(low: str, _today: datetime.date) -> str | None:
    found = _HOW_MANY.search(low)
    if not found or _figures(low):
        return None
    unit, span = found[1], found[2]
    days = {"leap year": 366, "year": 365, "decade": 3652, "century": 36524, "month of 30 days": 30, "fortnight": 14, "week": 7, "day": 1}[span]
    if _SECONDS[unit] > days * 86400:
        return None
    total = days * 86400 / _SECONDS[unit]
    each = 86400 / _SECONDS[unit]
    working = f"{days:,} days × {say(each)} = {total:,.0f}." if unit != "day" and total % 1 == 0 else f"{days:,} days."
    note = " A decade has two or three leap days; this counts two." if span == "decade" else ""
    return f"**{total:,.0f}**. A {span} is {working}{note}"


# --- a trip added up: "130 each for 2 of us plus 4 nights at 90 a night" -----------------------------

_HEADS = re.compile(rf"[$£€]?({_NUM}) (?:each|a head|a person|per person|pp|apiece)\b,? (?:for|times|x) (?:the )?({_NUM})(?: of us| people| adults| friends)?\b")
_AT_A_RATE = re.compile(rf"\b({_NUM}) (?:(night|day|week|month|hour|ticket|person|seat|room|flight|meal|coffee|box|pack)(?:e?s)?|people) (?:at|for|@|x) [$£€]?({_NUM})(?: (?:quid|pounds|dollars|euros))? (?:an? \w+|per \w+|each|pp)\b")


def _added_up(low: str, _today: datetime.date) -> str | None:
    """Two or more things bought by the number, each at its own price: every figure of the ask is in one of them."""
    parts = [(_value(m[2]), _value(m[1]), m) for m in _HEADS.finditer(low)] + [(_value(m[1]), _value(m[3]), m) for m in _AT_A_RATE.finditer(low)]
    if len(parts) < 2 or _figures(low) != 2 * len(parts):
        return None
    if not re.search(r"\b(?:what'?s|how much|total|altogether|in all|come to|cost|add up|work out)\b", low):
        return None
    parts.sort(key=lambda p: p[2].start())
    shown = " + ".join(f"{n:g} × {_sign(low)}{each:g}" for n, each, _m in parts)
    sums = " + ".join(f"{_sign(low)}{n * each:,g}" for n, each, _m in parts)
    return f"**{_sign(low)}{sum(n * each for n, each, _m in parts):,g}** in all: {shown}, which is {sums}."


_READERS = (_added_up, _overtime, _saving, _moving_time, _paint, _drive, _treadmill, _abroad, _dinner, _calendar)
#: Something to do or to write, or asked of what they keep, whatever figures it holds.
_NOT_A_SUM = re.compile(r"\b(?:remind\w*|my notes?|notebook|calendar)\b|^(?:please |can you )*(?:note|write|save|add|log|rewrite|summari[sz]e|translate)\b")


def answer(question: str, today: datetime.date) -> str | None:
    low = _plain(question)
    if len(low) > 600 or _NOT_A_SUM.search(low):
        return None
    return next((made for reader in _READERS if (made := reader(low, today))), None)
