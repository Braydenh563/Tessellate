"""Sums whose parts come from different places in one ask: the area of a room, an age on a day, fuel for a trip and
what it costs, what two jobs pay an hour once the journey is counted.

Each reader takes only what it can place: a figure left over means no answer."""

from __future__ import annotations

import datetime
import re

from tessellate.ai.composer_figures_words import N, plural, say
from tessellate.core.calendar_words import MONTHS

_N = N[1:-1]


def _no_figures(low: str, *read: str) -> bool:
    for piece in read:
        low = low.replace(piece, " ", 1)
    return not re.search(r"\d", low)


# --- the area of a room -----------------------------------------------------------------------

_LENGTH = r"(?:met(?:re|er)s?|feet|foot|ft|m)\b"
_SIDES = re.compile(rf"(?<![\d.])({_N}) ?({_LENGTH})? ?(?:by|x|×) ?({_N}) ?({_LENGTH})?")
_SQUARE = {"feet": r"(?:square|sq\.?) ?(?:feet|foot|ft)|ft2|ft²", "metres": r"(?:square|sq\.?) ?(?:met(?:re|er)s?|m)\b|\bm2\b|m²"}
_FOOT = 0.3048


def _area(low: str) -> str | None:
    """"a room of 4 m by 3.5 m, how many square feet"."""
    found = _SIDES.search(low)
    wanted = [unit for unit, said in _SQUARE.items() if re.search(said, low)]
    if not found or len(wanted) > 1 or not (wanted or re.search(r"\barea\b", low)):
        return None
    units = {"feet" if u.startswith("f") else "metres" for u in (found[2], found[4]) if u}
    if len(units) != 1 or not _no_figures(low.replace("m2", ""), found[0]):
        return None
    return _area_said(float(found[1]), float(found[3]), units.pop(), wanted)


def _area_said(a: float, b: float, given: str, wanted: list[str]) -> str:
    area = a * b
    if not wanted or wanted[0] == given:
        return f"**{say(round(area, 2))} square {given}**. {say(a)} × {say(b)}."
    other = area / _FOOT**2 if given == "metres" else area * _FOOT**2
    return f"**About {say(round(other, 1))} square {wanted[0]}**. {say(a)} × {say(b)} = {say(round(area, 2))} square {given}, and one square foot is 0.0929 square metres."


# --- an age on a day --------------------------------------------------------------------------

_MONTH = "|".join(f"{m[:3].lower()}(?:{m[3:].lower()})?" for m in MONTHS[-12:])
_DATE = rf"(?:\d{{1,2}}(?:st|nd|rd|th)?(?: of)? (?:{_MONTH}),? (?:19|20)\d\d|(?:{_MONTH}) \d{{1,2}}(?:st|nd|rd|th)?,? (?:19|20)\d\d|\d{{1,2}}/\d{{1,2}}/(?:19|20)\d\d|(?:19|20)\d\d-\d\d-\d\d)"
_BORN = re.compile(rf"\bborn(?: on| in)? (?P<born>{_DATE})")
_ON = re.compile(rf"\b(?:on|at|by) (?:the )?(?P<on>{_DATE}|today)\b")


def _date(said: str) -> datetime.date | None:
    said = re.sub(r"(\d)(?:st|nd|rd|th)\b|\bof\b|,", r"\1", said)
    said = " ".join(said.split())
    for form in ("%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.datetime.strptime(said, form).date()
        except ValueError:
            continue
    return None


def _age(low: str, today: datetime.date) -> str | None:
    """"born 3 march 1990, how old on 2 march 2026"."""
    born = _BORN.search(low)
    if not born or not re.search(r"\bhow old\b|\bwhat age\b", low):
        return None
    rest = low[:born.start()] + " " + low[born.end():]
    asked = _ON.search(rest)
    first = _date(born["born"])
    then = today if not asked or asked["on"] == "today" else _date(asked["on"])
    if not first or not then or then < first or not _no_figures(rest, asked[0] if asked else ""):
        return None
    had = (then.month, then.day) >= (first.month, first.day)
    years = then.year - first.year - (not had)
    day = lambda d: f"{d.day} {d:%B %Y}"  # noqa: E731
    return f"**{years}** on {day(then)}. Born {day(first)}, so that year's birthday {'has come' if had else 'is still to come'}."


# --- fuel for a journey, and its cost ---------------------------------------------------------

_PER_100 = re.compile(rf"(?<![\d.])({_N}) ?(?:l|lit(?:re|er)s?) ?(?:per|/|every|a|to) ?100 ?(?:km|kilomet(?:re|er)s?)")
_MPG = re.compile(rf"(?<![\d.])({_N}) ?(?:mpg|miles (?:per|to the|a) gallon)")
_DISTANCE = re.compile(rf"(?<![\d.])({_N}) ?-?(km|kilomet(?:re|er)s?|miles?)\b")
_LITRE_PRICE = re.compile(rf"(£)?(?<![\d.])({_N}) ?(p|pence)? (?:per|a|each|/) ?lit(?:re|er)")
_LITRES_PER_UK_GALLON = 4.54609


def _fuel(low: str) -> str | None:
    """"6.5 litres per 100km, a 340 km trip, 1.80 a litre": the litres, and the money when a price is said."""
    rate = _PER_100.search(low) or _MPG.search(low)
    if not rate:
        return None
    rest = low[:rate.start()] + " " + low[rate.end():]
    price = _LITRE_PRICE.search(rest)
    rest = rest if not price else rest[:price.start()] + " " + rest[price.end():]
    trips = list(_DISTANCE.finditer(rest))
    if len(trips) != 1 or not _no_figures(rest, trips[0][0]) or not re.search(r"\bhow (?:much|many)\b|\bcosts?\b|\bwhat\b", low):
        return None
    by_mile = rate.re is _MPG
    if by_mile != trips[0][2].startswith("mile") or not float(rate[1]):
        return None
    lead, litres, working = _burnt(float(trips[0][1]), float(rate[1]), by_mile)
    return _costed(low, price, lead, litres, working)


def _burnt(far: float, rate: float, by_mile: bool) -> tuple[str, float, str]:
    """(the fuel as said first, in litres, the working)."""
    if by_mile:
        gallons = far / rate
        litres = gallons * _LITRES_PER_UK_GALLON
        lead = f"{say(round(gallons, 1))} UK gallons, about {say(round(litres, 1))} litres"
        return lead, litres, f"{say(far)} ÷ {say(rate)} = {say(round(gallons, 2))} gallons"
    litres = far * rate / 100
    return f"{say(round(litres, 1))} litres", litres, f"{say(far)} ÷ 100 × {say(rate)} = {say(round(litres, 2))} litres"


def _costed(low: str, price: re.Match | None, lead: str, litres: float, working: str) -> str:
    if not price:
        missing = " Tell me the price a litre and I'll cost it." if re.search(r"\bcosts?\b", low) else ""
        return f"**{lead}**. {working}.{missing}"
    each = float(price[2]) / (100 if price[3] else 1)
    sign = "£" if price[1] or price[3] or "£" in low else ""
    total = f"{sign}{litres * each:,.2f}"
    return f"**{lead}, costing {total}**. {working}, and × {sign}{each:,.2f} = {total}."


# --- two jobs, an hour of each ----------------------------------------------------------------

_HOURS_A_WEEK, _WEEKS, _DAYS = 37.5, 48, 5
_SECOND = re.compile(r"\b(?:job|offer|option) (?:b|2|two)\b")
_FIRST = re.compile(r"\b(?:job|offer|option) (?:a|1|one)\b")
_PAY = re.compile(rf"(?<![\d.])£?(?:(?P<k>{_N}) ?k\b|(?P<full>\d{{2,3}},\d{{3}}|\d{{5,6}})\b)")
_JOURNEY = re.compile(r"(?<![\d.])(?P<n>\d+(?:\.\d+)?|an?|half an)[ -]?(?P<unit>hours?|hrs?|h|min(?:ute)?s?)\b(?: of)?(?P<tail>[^,.;]{0,25})")
_NO_JOURNEY = re.compile(r"\b(?:work(?:ing)? from home|remote|wfh|no commute)\b")


def _day_minutes(part: str) -> float | None:
    """The journey there and back, in minutes a day; None unless it is said once."""
    if _NO_JOURNEY.search(part):
        return 0.0 if not _JOURNEY.search(part) else None
    found = list(_JOURNEY.finditer(part))
    if len(found) != 1:
        return None
    one = found[0]
    n = {"a": 1.0, "an": 1.0, "half an": 0.5}.get(one["n"]) or float(one["n"])
    minutes = n * (60 if one["unit"].startswith("h") else 1)
    return minutes if re.search(r"\ba day\b|\bdaily\b|\bin total\b|\bround trip\b", one["tail"]) else minutes * 2


def _jobs(low: str) -> str | None:
    """"job A pays 38000 with a 1 hour commute each way, job B pays 35000 and is a 10 min walk"."""
    first, second = _FIRST.search(low), _SECOND.search(low)
    if not first or not second or first.start() > second.start():
        return None
    made = []
    for part in (low[first.start():second.start()], low[second.start():]):
        pay, minutes = list(_PAY.finditer(part)), _day_minutes(part)
        if len(pay) != 1 or minutes is None:
            return None
        money = float(pay[0]["k"]) * 1000 if pay[0]["k"] else float(pay[0]["full"].replace(",", ""))
        travel = minutes * _DAYS * _WEEKS / 60
        made.append((money, travel, money / (_HOURS_A_WEEK * _WEEKS + travel)))
    best = 0 if made[0][2] >= made[1][2] else 1
    name, other = "AB"[best], "AB"[1 - best]
    sign = "$" if "$" in low else "£"
    saved, gap = made[1 - best][1] - made[best][1], made[1 - best][0] - made[best][0]
    if saved > 0 and gap > 0:
        why = f"It pays {sign}{gap:,.0f} a year less and saves about {plural(round(saved), 'hour')} of travel, so {other} buys each of those hours at only {sign}{gap / saved:,.2f}."
    else:
        why = f"An hour given to it, travel included, earns {sign}{made[best][2]:,.2f} against {sign}{made[1 - best][2]:,.2f}."
    rows = "\n".join(f"| {'AB'[i]} | {sign}{m:,.0f} | {round(t):,} | {sign}{h:,.2f} |" for i, (m, t, h) in enumerate(made))
    return (f"**Take {name}, on these figures.** {why}\n\n| Job | Pay a year | Travel hours a year | Pay per hour given |\n|---|---|---|---|\n{rows}\n\n"
            f"I counted {say(_HOURS_A_WEEK)} hours a week, {_WEEKS} weeks and {_DAYS} days in. Fares, the work itself and where each leads could change the pick.")


# --- so many each, out of a number ------------------------------------------------------------

_CUT = re.compile(r"(?<![\d.])(\d+) (slices|pieces|sweets|biscuits|cookies|cakes|chocolates|apples)\b")
_EACH = re.compile(r"(?<![\d.])(\d+) (?:people|of us|kids|children|friends)(?: each)? (?:eat|eats|ate|have|has|had|take|takes|took) (\d+)(?: (?:slices|pieces))? each\b")


def _left_over(low: str) -> str | None:
    """"cut into 8 slices and 3 people eat 2 each"."""
    whole, taken = _CUT.search(low), _EACH.search(low)
    if not whole or not taken or not re.search(r"\bleft\b", low) or not _no_figures(low, taken[0], whole[0]):
        return None
    total, heads, each = int(whole[1]), int(taken[1]), int(taken[2])
    left = total - heads * each
    return f"**{left} left**. {total} − {heads} × {each} = {left}." if left >= 0 else None


# --- the two ends of a short, settled list ----------------------------------------------------

#: (smallest, biggest), with what "biggest" is measured by where that could be argued.
_ENDS = {
    "planet": ("**Mercury** is the smallest planet", "**Jupiter** is the biggest planet"),
    "ocean": ("**The Arctic** is the smallest ocean", "**The Pacific** is the biggest ocean"),
    "continent": ("**Australia** (Oceania) is the smallest continent", "**Asia** is the biggest continent"),
    "country": ("**Vatican City** is the smallest country by area", "**Russia** is the biggest country by area"),
}
_END = re.compile(r"\b(smallest|littlest|biggest|largest)\b")


def ends(low: str) -> str | None:
    """"which is the smallest planet, and which is the biggest": each half asked, in the order asked."""
    things = [t for t in _ENDS if re.search(rf"\b{t}\b", low)]
    asked = _END.findall(low)
    plain = re.match(r"(?:so )?(?:which|what)(?:'s| is| are)\b|(?:name|tell me) the\b", low)
    if len(things) != 1 or not asked or not plain or len(low.split()) > 20 or re.search(r"\b(?:in|on) (?!the (?:world|solar system)|our solar system|earth)", low):
        return None
    said = dict.fromkeys(_ENDS[things[0]][0 if word in ("smallest", "littlest") else 1] for word in asked)
    return ". ".join(said) + "."


# --- so much at a price each ------------------------------------------------------------------

_AT = re.compile(rf"(£)?(?<![\d.])({_N}) ?(p|pence)? (?:a|per|each) (litre|liter|kilo|kg|metre|meter)\b")


def _priced(low: str) -> str | None:
    """"petrol is 1.50 a litre and i need 40 litres"."""
    price = _AT.search(low)
    if not price:
        return None
    rest = low[:price.start()] + " " + low[price.end():]
    much = re.search(rf"(?<![\d.£])({_N}) ?{price[4][:3]}\w*", rest)
    if not much or not _no_figures(rest, much[0]) or not re.search(r"\bhow much\b|\bwhat(?:'s| is|s)?\b|\bcost\b|\btotal\b", rest):
        return None
    each = float(price[2]) / (100 if price[3] else 1)
    sign = "£" if price[1] or price[3] or "£" in low else ""
    total = f"{sign}{each * float(much[1]):,.2f}"
    return f"**{total}**. {say(float(much[1]))} × {sign}{each:,.2f} = {total}."


def answer(low: str, today: datetime.date) -> str | None:
    """`low` is the ask in lower case, number words already figures."""
    return _area(low) or _age(low, today) or _fuel(low) or _priced(low) or _jobs(low) or _left_over(low)
