"""Everyday figure questions, however they are said: percentages, money, rates, packs, speeds, and small puzzles.

Each reader takes one kind of question in the words people use for it, and answers only when every figure in the ask has
a place in the working: a figure left over means the question was not understood, and a wrong answer is far worse than
none. The clock, the calendar and ages are in `composer_figures_when`, units and recipes in `composer_figures_kitchen`."""

from __future__ import annotations

import datetime
import math
import re

from tessellate.ai import composer_figures_kitchen as kitchen, composer_figures_when as when, composer_maths_figures, utilities
from tessellate.ai.composer_figures_words import MONEY, N, duration, figures, lasting, money, only, plural, said, say
from tessellate.ai.composer_request import Request

# --- percentages -----------------------------------------------------------------------

_PC = rf"{N} ?(?:%|percent\b|per ?cent\b)"
_RISES = r"up|goes up|going up|went up|rises?|rose|raised?|increas\w*|grows?|grew"
_FALLS = r"down|goes down|going down|went down|drops?|dropp\w*|falls?|fell|decreas\w*|reduc\w*|lower\w*|cut"


def _changed(low: str) -> str | None:
    """"my rent is 850 and it's going up 4%": the figure after the rise or the fall."""
    rates = re.findall(_PC, low)
    up, down = re.search(rf"\b(?:{_RISES})\b", low), re.search(rf"\b(?:{_FALLS})\b", low)
    if len(rates) != 1 or bool(up) == bool(down) or re.search(r"\b(?:off|discount|vat|tax|gst|tip|interest|before|was it|original\w*|every|each|what percent\w*|how much did)\b", low):
        return None
    rest = re.sub(_PC, " ", low)
    if len(found := figures(rest)) != 1:
        return None
    start, rate = found[0], float(rates[0])
    part = start * rate / 100
    end = start + part if up else start - part
    return f"**{money(low, end)}**. {say(rate)}% of {say(start)} is {say(part)}, and {say(start)} {'+' if up else '−'} {say(part)} = {say(end)}."


_OLD = rf"\b(?:was|used to be|from|originally|normally|rrp) (?:about )?{MONEY}"
_NEW = rf"\b(?:now(?: it'?s| its| it is| is)?|paid|to|is|for|got it for) {MONEY}"


def _between_two(low: str) -> str | None:
    """"was 75 and i paid 60, what percentage off": the change as a share of where it started."""
    if not re.search(r"%|\bper ?cent", low):
        return None
    old = re.search(_OLD, low)
    new = re.search(_NEW, low[old.end():]) if old else None
    if not new or not only(low, float(old[1]), float(new[1])) or not float(old[1]):
        return None
    a, b = float(old[1]), float(new[1])
    by = abs(b - a) / a * 100
    if re.search(r"\bchange\b|\b(?:in|de)crease", low):
        return f"**{'A decrease' if b < a else 'An increase'} of {say(by)}%**. The change is {say(abs(b - a))}, and {say(abs(b - a))} ÷ {say(a)} = {say(by)}%."
    way = "off" if b < a and re.search(r"\boff\b|discount", low) else "less" if b < a else "more"
    return f"**{say(by)}% {way}**. The change is {say(abs(b - a))}, and {say(abs(b - a))} ÷ {say(a)} = {say(by)}%."


_LESS = rf"{_PC}(?: (?:off|discount))"


def _twice_off(low: str) -> str | None:
    """"40% off 80 then another 10% off": the second comes off what the first left, never the two added."""
    cuts = [float(f) for f in re.findall(rf"{N} ?(?:%|percent|per cent) (?:off|discount)", low)] or []
    if len(cuts) < 2 or len(found := figures(re.sub(_LESS, " ", low))) != 1:
        return None
    price, steps = found[0], []
    for cut in cuts:
        left = price * (1 - cut / 100)
        steps.append(f"{money(low, price)} less {say(cut)}% is {money(low, left)}")
        price = left
    together = 100 - 100 * math.prod(1 - c / 100 for c in cuts)
    return f"**{money(low, price)}**. {', then '.join(steps)}, so {say(together)}% off in all."


def _with_vat(low: str) -> str | None:
    """"add vat to 200": at the rate said, or at the UK's 20% and saying so."""
    if not re.search(r"\bvat\b", low) or not re.search(r"\b(?:add\w*|plus|with|includ\w*|inc|on top)\b", low):
        return None
    if re.search(r"\b(?:before|without|excluding|remove|take off|ex|did|off|tip)\b", low):
        return None
    rates = re.findall(_PC, low)
    found = figures(re.sub(_PC, " ", low))
    if len(rates) > 1 or len(found) != 1:
        return None
    rate, price = float(rates[0]) if rates else 20.0, found[0]
    total = price * (1 + rate / 100)
    named = "" if rates else " at the UK standard rate of 20%"
    return f"**{money(low, total)}**{named}. {say(price)} + {say(rate)}% ({money(low, price * rate / 100)}) = {money(low, total)}."


# --- a bill between people -------------------------------------------------------------

_WAYS = re.compile(rf"\b{N} (?:ways|people|of us|friends)\b|\b(?:between|among) {N}\b|\bwe(?: are|'re)? {N}\b(?= (?:people|of us))")


def _tip_split(low: str) -> str | None:
    """"bill is 84, 10% tip, split 4 ways": the tip on, then the shares."""
    rates, ways = re.findall(_PC, low), _WAYS.search(low)
    uneven = re.search(r"\bno \w+\b|\bonly\b|\bif i (?:had|didn't|didnt)\b", low)  # "my share if i had no wine" is not an even split
    if uneven or len(rates) != 1 or not re.search(r"\b(?:tip|service)\b", low) or not ways or not re.search(r"\b(?:split|each|shar\w*|divid\w*|per person)\b", low):
        return None
    count = float(next(g for g in ways.groups() if g))
    bill = figures(re.sub(_PC, " ", low[:ways.start()] + " " + low[ways.end():]))
    if len(bill) != 1 or count < 2 or count % 1:
        return None
    rate = float(rates[0])
    total = math.floor(bill[0] * (100 + rate) + 0.5 + 1e-9) / 100  # to the penny, half up, as a till does
    return f"**{money(low, total / count)} each**. {say(bill[0])} plus {say(rate)}% is {money(low, total)}, and ÷ {say(count)} = {money(low, total / count)}."


# --- rates -----------------------------------------------------------------------------


def _fuel(low: str) -> str | None:
    """"i drove 350 miles and used 40 litres": how far on each litre or gallon."""
    far = re.findall(rf"{N} ?(miles?|km|kilometres?|kilometers?)\b(?! (?:per|a|an)\b)", low)
    fuel = re.findall(rf"{N} ?(litres?|liters?|gallons?|l)\b", low)
    if len(far) != 1 or len(fuel) != 1 or not only(low, float(far[0][0]), float(fuel[0][0])) or not float(fuel[0][0]):
        return None
    asked = re.search(r"\bmpg\b|\b(miles?|km|kilometres?) (?:per|a|to the) (litre|liter|gallon)\b|\bfuel (?:economy|consumption)\b", low)
    if not asked:
        return None
    distance, unit, used = float(far[0][0]), "km" if far[0][1].startswith("k") else "mile", float(fuel[0][0])
    litres = fuel[0][1][0] == "l"
    if "mpg" in asked[0] or asked[2] == "gallon":
        return _per_gallon(distance, unit, used, litres)
    if asked[2] and not litres or asked[1] and asked[1][0] != unit[0]:
        return None
    each = distance / used
    name = unit if unit == "km" else "miles"
    per = "litre" if litres else "gallon"
    return f"**{say(each)} {name} per {per}**. {say(distance)} ÷ {say(used)} = {say(each)}."


def _per_gallon(distance: float, unit: str, used: float, litres: bool) -> str | None:
    if unit != "mile":
        return None
    if not litres:
        return f"**{distance / used:.1f} mpg**. {say(distance)} miles ÷ {say(used)} gallons."
    uk, us = (distance / (used / utilities.UNITS[name][1]) for name in ("uk gallon", "us gallon"))
    return f"**{uk:.1f} mpg** in UK gallons, {us:.1f} with US ones. {say(used)} litres is {used / utilities.UNITS['uk gallon'][1]:.2f} UK gallons."


_PERIODS = {"hour": 0, "day": 0, "week": 52, "fortnight": 26, "month": 12, "year": 1}
_PERIOD_SAID = {"hourly": "hour", "weekly": "week", "monthly": "month", "yearly": "year", "annually": "year", "annual": "year"}
_EARNED = re.compile(rf"{MONEY} (?:\w+ )?(?:an|a|per|each|every) (hour|week|fortnight|month|year)\b")
_A_WEEK = re.compile(rf"\b{N} ?(?:hours?|hrs?)(?: (?:a|per|each|every) week| weeks?)?\b")
_WANTED = re.compile(r"(?:(?<!\d)(?<!\d ))\b(?:a|an|per|each) (hour|week|fortnight|month|year)\b|\b(hourly|weekly|monthly|yearly|annual(?:ly)?)\b")


def _pay(low: str) -> str | None:
    """"26000 a year is how much a week", "12.50 an hour 20 hours a week how much a month"."""
    rate = _EARNED.search(low)
    if not rate or re.search(r"%|\b(?:tax|rent|save|saving|spen[dt]|day)\b", low):
        return None
    rest = low[:rate.start()] + " | " + low[rate.end():]
    hours = _A_WEEK.search(rest)
    rest = rest[:hours.start()] + " | " + rest[hours.end():] if hours else rest
    wanted = {_PERIOD_SAID.get(a or b, a or b) for a, b in _WANTED.findall(rest)}
    if len(wanted) != 1 or figures(rest):
        return None
    amount, per, to = float(rate[1]), rate[2], wanted.pop()
    if per == to or ("hour" in (per, to)) != bool(hours) or hours and not float(hours[1]):
        return None
    return _paid(low, amount, per, to, float(hours[1]) if hours else 0)


def _paid(low: str, amount: float, per: str, to: str, hours: float) -> str:
    yearly = amount * (hours * 52 if per == "hour" else _PERIODS[per])
    result = yearly / (hours * 52 if to == "hour" else _PERIODS[to])
    if per == "hour":
        working = f"{say(hours)} × {money(low, amount)} × 52 weeks = {money(low, yearly)} a year"
        working += "" if to == "year" else f", ÷ {_PERIODS[to]}"
    elif to == "hour":
        working = f"{money(low, yearly)} a year ÷ 52 weeks ÷ {say(hours)} hours"
    else:
        working = f"{money(low, yearly)} a year ÷ {_PERIODS[to]}" if to != "year" else f"{money(low, amount)} × {_PERIODS[per]}"
    return f"**{money(low, result)} {'an' if to == 'hour' else 'a'} {to}**, before tax. {working}."


_MEASURE = r"(kg|kilos?|g|grams?|ml|l|litres?|liters?)"
_PER = re.compile(rf"\b(?:per|a|an|each|for each|for every) (?:(\d+) ?)?{_MEASURE}\b")


def _size(amount: float, unit: str) -> tuple[str, float]:
    """(mass or volume, the amount in grams or millilitres), from the app's own unit table."""
    dimension, size, _name = utilities.UNITS[unit]
    return dimension, amount * size * 1000


def _unit_price(low: str) -> str | None:
    """"price per 100g if 750g costs 3"."""
    per = _PER.search(low)
    stated = per and re.search(r"\d ?(?:p|c)? ?$", low[:per.start()])  # "1.50 a litre" is the price, not the thing asked for
    if not per or stated or not re.search(r"\b(?:price|cost\w*|how much|what)\b|[$£€]", low):
        return None
    rest = low[:per.start()] + " | " + low[per.end():]
    pack = re.search(rf"\b{N} ?{_MEASURE}\b", rest)
    if not pack:
        return None
    priced = figures(rest[:pack.start()] + " | " + rest[pack.end():])
    want = float(per[1] or 1)
    kind, size = _size(float(pack[1]), pack[2])
    if len(priced) != 1 or not size or _size(want, per[2])[0] != kind:
        return None
    each = priced[0] * _size(want, per[2])[1] / size
    name = f"{per[1] + ' ' if per[1] else ''}{per[2]}"
    return f"**{money(low, round(each, 4))} per {name}**. {money(low, priced[0])} × {say(_size(want, per[2])[1])} ÷ {say(size)}."


_PRICE = r"(?:[$£€]\s?(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?) ?(p|c|pence|cents?)\b|(\d+(?:\.\d+)?))"
_PACK = rf"{N} ?(?:-| )?(kg|kilos?|g|grams?|ml|l|litres?|liters?|cans?|bottles?|packs?|eggs?|rolls?|bars?|tins?|bags?)\b(?: (?:of )?(?!for\b|at\b|costs?\b)[a-z]+)?"
_OFFER = re.compile(rf"\b{_PACK} (?:for|at|costs?|is) {_PRICE}")
_COUNTED = ("can", "bottle", "pack", "egg", "roll", "bar", "tin", "bag")


def _offer(found: re.Match) -> tuple[str, float, float, str]:
    """(what it is measured in, how much of it, the price, the pack as said)."""
    count, unit = float(found[1]), found[2]
    price = float(found[3] or found[4] or found[6]) / (100 if found[5] else 1)
    one = unit.rstrip("s") if unit.rstrip("s") in _COUNTED else ""
    kind, size = (one, count) if one else _size(count, unit)
    return kind, size, price, f"{say(count)} {unit}"


def _better_deal(low: str) -> str | None:
    """"500g for 2 or 750g for 2.70": both unit prices, the cheaper and the saving."""
    if not re.search(r"\b(?:better|cheaper|best|which|value|deal)\b", low):
        return None
    found = list(_OFFER.finditer(low))
    if len(found) != 2 or figures(_OFFER.sub(" ", low)):
        return None
    packs = [_offer(f) for f in found]
    if packs[0][0] != packs[1][0] or not packs[0][1] or not packs[1][1]:
        return None
    base, name = _per_what(packs)
    each = [p[2] * base / p[1] for p in packs]
    if math.isclose(each[0], each[1], rel_tol=1e-9):
        return f"**Neither: they cost the same**, {money(low, each[0])} per {name}."
    best = each.index(min(each))
    places = 2 if round(each[0], 2) != round(each[1], 2) else 3
    sign = next((s for s in "$£€" if s in low), "")
    cheap, dear = (f"{sign}{v:.{places}f}" for v in (min(each), max(each)))
    pack = packs[best]
    saving = (max(each) - min(each)) * pack[1] / base
    return f"**The {pack[3]}** is better value: {cheap} per {name} against {dear}. That saves {money(low, round(saving, 2))} on {pack[3]}."


def _per_what(packs: list) -> tuple[float, str]:
    """The amount a unit price is given for, and its name."""
    kind, smallest = packs[0][0], min(p[1] for p in packs)
    if kind == "mass":
        return 100, "100 g"
    if kind == "volume":
        return (100, "100 ml") if smallest < 1000 else (1000, "litre")
    return 1, kind


# --- averages, speeds ------------------------------------------------------------------

_LISTING = re.compile(r"\b(?:what(?:'s| is| are)?|whats|the|average|mean|of|and|is|my|our|scores?|marks?|grades?|numbers?|were|was|are|these|this|work out|calculate|find|give me|can you)\b|[,:;&?!]|\.(?= |$)")


#: "i scored 72, 85 and 91 on my tests. what's my average": who got the figures and what for, round the list itself.
_SCORED = re.compile(r"^(?:i|he|she|they|we|my \w+) (?:scored|got|ran|had|made|earned|spent|walked|slept|paid|have|has) (?=[$£€]?\d)|(?<=\d) (?:hours |km |miles |minutes |points )?(?:on|in|for|over|at|this|last) (?:(?:my|the|this|last|three|four|five|our|his|her|\w+) ){0,2}[a-z]+(?=[.,;?!]| what)")


def _average(low: str) -> str | None:
    """A list of figures and nothing else but the asking."""
    if not re.search(r"\b(?:average|mean)\b", low):
        return None
    told = _SCORED.sub("", low)
    values = figures(told)
    if len(values) < 2 or _LISTING.sub(" ", re.sub(r"\d+(?:\.\d+)?", " ", told)).strip():
        return None
    total = sum(values)
    return f"**{say(total / len(values))}**. {' + '.join(map(say, values))} = {say(total)}, divided by {len(values)}."


_SPEED = re.compile(rf"{MONEY}\s?(km/h|kmh|kph|km per hour|kilometres per hour|kilometers per hour|km an hour|mph|miles per hour|miles an hour)", re.I)
_FAR = re.compile(rf"{MONEY}\s?(km|kilomet(?:re|er)s?|miles?|mi)\b(?!\s?(?:/|per|an? ))", re.I)
def _both_ways(low: str) -> str | None:
    """There at one speed and back at another, over the same road: not the middle of the two."""
    speeds = _SPEED.findall(low)
    if len(speeds) != 2 or not re.search(r"\baverage\b", low) or not re.search(r"\b(?:back|return\w*|round trip|home|other way)\b", low):
        return None
    (a, unit), (b, other) = ((float(v), "mph" if u.startswith("m") else "km/h") for v, u in speeds)
    if unit != other or not only(low, a, b) or not a or not b:
        return None
    mean = 2 * a * b / (a + b)
    return f"**{say(mean)} {unit}**. Over the same distance each way it is 2 × {say(a)} × {say(b)} ÷ ({say(a)} + {say(b)})."


def _moving(low: str) -> str | None:
    """Two of speed, distance and time give the third."""
    if re.search(r"\b(?:back|return\w*|round trip|then)\b", low):
        return None
    speeds = list(_SPEED.finditer(low))
    rest = _SPEED.sub(" | ", low)
    fars, took = list(_FAR.finditer(rest)), duration(rest)
    if len(speeds) == 1 and len(fars) == 1 and not took:
        return _time_taken(low, speeds[0], fars[0])
    if len(speeds) == 1 and took and not fars:
        return _distance(low, speeds[0], took)
    if not speeds and len(fars) == 1 and took:
        return _speed(low, fars[0], took)
    return None


_PACE = re.compile(rf"\b(?:at |of )?(?:an? )?{N}(?::(\d\d))? ?(?:min(?:ute)?s?)?(?: ?(?:/|per|an?|a) ?)(km|kilomet(?:re|er)|mile)s?\b")


def _pace(low: str) -> str | None:
    """How long a run takes at so many minutes a kilometre."""
    pace, rest = _PACE.search(low), _PACE.sub(" | ", low)
    far = _FAR.search(rest)
    if not pace or not far or not re.search(r"\bhow long\b|\btime\b|\bfinish\b", low) or re.search(r"\bconvert\b|\b(?:in|to) (?:miles|km)\b", low) or not re.search(r"\bmin|:\d\d", pace[0]) or not only(rest, float(far[1])):
        return None
    each = float(pace[1]) + int(pace[2] or 0) / 60
    long, a_mile, goes_in_miles = float(far[1]), pace[3] == "mile", far[2].startswith("m")
    count = long * (1.609344 if goes_in_miles else 1) / (1.609344 if a_mile else 1)
    turned = f" ({say(long)} {'miles' if goes_in_miles else 'km'} is {say(round(count, 2))} {'miles' if a_mile else 'km'})" if goes_in_miles != a_mile else ""
    whole, seconds = divmod(round(count * each * 60), 60)
    took = f"{lasting(whole)}{f' {seconds} seconds' if seconds else ''}"
    return f"**{took}**. {say(round(count, 2))} × {say(round(each, 2))} minutes{turned}."


def _time_taken(low: str, speed: re.Match, far: re.Match) -> str | None:
    miles = speed[2].startswith("m")
    if not re.search(r"\bhow long\b|\btime\b|\bwhen\b", low) or miles != far[2].startswith("m") or not only(low, float(speed[1]), float(far[1])) or not float(speed[1]):
        return None
    hours = float(far[1]) / float(speed[1])
    return f"**{lasting(hours * 60)}**. {say(float(far[1]))} ÷ {say(float(speed[1]))} = {say(hours)} hours."


def _distance(low: str, speed: re.Match, took: tuple) -> str | None:
    if not re.search(r"\bhow far\b|\bdistance\b", low) or not only(low, float(speed[1]), *took[2]):
        return None
    unit = "miles" if speed[2].startswith("m") else "km"
    far = float(speed[1]) * took[0] / 60
    return f"**{say(far)} {unit}**. {say(float(speed[1]))} × {say(took[0] / 60)} hours."


def _speed(low: str, far: re.Match, took: tuple) -> str | None:
    if not re.search(r"\bhow fast\b|\bspeed\b|\bmph\b|\bkm/?h\b", low) or not only(low, float(far[1]), *took[2]) or not took[0]:
        return None
    unit = "km/h" if far[2].startswith("k") else "mph"
    fast = float(far[1]) / (took[0] / 60)
    hours = f"{took[0] / 60:.4g}"
    return f"**{say(fast)} {unit}** on average. {say(float(far[1]))} ÷ {hours} hours ({lasting(took[0])})."


# --- puzzles ---------------------------------------------------------------------------

_SUM = rf"\b(?:add(?:s|ing)?(?: up)? to|sum (?:of|is)|have a sum of|total(?:s|ling)?(?: of)?|make) {N}"
_APART = rf"\b(?:differ(?:s|ing)? by|difference (?:of|is)|have a difference of) {N}"
_TIMES = rf"\b(?:multipl(?:y|ies|ied) to(?: make)?|product (?:of|is)|have a product of) {N}"


def _two_numbers(low: str) -> str | None:
    """Two numbers from their sum and their difference or product."""
    asked = re.sub(r"\b2 numbers\b", "two numbers", low)
    if "two numbers" not in asked:
        return None
    total, apart, times = (re.search(p, asked) for p in (_SUM, _APART, _TIMES))
    total = total or re.search(rf"\band (?:add|sum) (?:up )?to {N}", asked)
    if not total or bool(apart) == bool(times):
        return None
    s, other = float(total[1]), float((apart or times)[1])
    if not only(asked, s, other):
        return None
    gap = other if apart else math.sqrt(s * s - 4 * other) if s * s >= 4 * other else None
    if gap is None:
        return None
    one, two = (s + gap) / 2, (s - gap) / 2
    check = f"{say(one)} + {say(two)} = {say(s)} and " + (f"{say(one)} − {say(two)} = {say(gap)}" if apart else f"{say(one)} × {say(two)} = {say(other)}")
    if not math.isclose(float(say(one).replace(",", "")) + float(say(two).replace(",", "")), s):
        return None
    return f"**{say(one)} and {say(two)}**. {check}."


_TERM = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)?x(?![a-z])|(?<![\w.])(\d+(?:\.\d+)?)(?![\w.])")


def _terms(said: str) -> list[tuple[float, float]]:
    """How many x, or how many degrees, each angle is."""
    return [(float(k or 1), 0.0) if not n else (0.0, float(n)) for k, n in (m.groups() for m in _TERM.finditer(said))]


def _third_angle(low: str, two: list[float]) -> str | None:
    if len(two) != 2 or sum(two) >= 180 or not re.search(r"\b(?:third|3rd|other|last|missing)\b", low):
        return None
    return f"**{say(180 - sum(two))} degrees**. The angles of a triangle come to 180, less {' and '.join(map(say, two))}."


def _triangle(low: str) -> str | None:
    """"angles of a triangle are x, 2x and 3x": they come to 180."""
    if "angle" not in low or "triangle" not in low or re.search(r"\b(?:right|isosceles|exterior|equilateral|area|side)\b", low):
        return None
    asked = re.sub(r"\b(?:what is|whats|what's|find|solve for|work out|value of) x\b|\b(?:two|three|2|3) angles\b|\b(?:third|3rd)\b", " ", low)
    terms = _terms(asked)
    xs, known = sum(t[0] for t in terms), sum(t[1] for t in terms)
    if not xs:
        return _third_angle(low, [t[1] for t in terms])
    if len(terms) != 3 or known >= 180:
        return None
    x = (180 - known) / xs
    angles = [say(k * x + n) for k, n in terms]
    return f"**x = {say(x)}**, so the angles are {angles[0]}, {angles[1]} and {angles[2]} degrees. {say(xs)}x{f' + {say(known)}' if known else ''} = 180."


_RUN = re.compile(rf"\b(?:from )?{N} (?:to|through|up to|and|-) ?{N}\b")


def _run_of_numbers(low: str) -> str | None:
    """"sum of 1 to 100"."""
    run = _RUN.search(low)
    if not run or not re.search(r"\b(?:sum|add\w*|total)\b", low) or " and " in run[0] and "between" not in low:
        return None
    asked = low[:run.start()] + " " + low[run.end():]
    plain = re.sub(r"\b(?:what(?:'s| is)?|whats|the|sum|of|all|numbers?|whole|integers?|from|add(?:ed)?|up|together|total|if you|i|between|work out|calculate|find)\b", " ", asked)
    a, b = float(run[1]), float(run[2])
    if plain.strip(" ,") or "between" in low or a % 1 or b % 1 or not 0 <= a < b <= 10**7:
        return None
    total = (a + b) * (b - a + 1) / 2
    return f"**{say(total)}**. {say(b - a + 1)} numbers averaging {say((a + b) / 2)}."


_STEP = re.compile(
    r"(?:,? ?(?:and then|then|and)\b|,)? ?(?:(?P<op>plus|add(?: on)?|\+|minus|subtract|take away|take off|less|-|times|multiply(?: it)? by|multiplied by|x|\*|divided? (?:it )?by|over|/) ?(?P<n>\d+(?:\.\d+)?)"
    r"|(?P<act>halve|half|double|triple|treble|square)(?: (?:it|that|the (?:answer|result)))?)(?![\w.])")
_STARTS = re.compile(rf"^(?:(?:what(?:'s| is)?|whats|take|start(?:ing)? (?:with|at)|work out|calculate|i have|you have) )?{N}")
_OPS = {"plus": "+", "add": "+", "add on": "+", "+": "+", "minus": "−", "subtract": "−", "take away": "−", "take off": "−", "less": "−", "-": "−",
        "halve": "÷2", "half": "÷2", "double": "×2", "triple": "×3", "treble": "×3", "square": "²"}


def _chain(low: str) -> str | None:
    """"1000 minus 387 and then halve it": each step on the last, in the order said."""
    start = _STARTS.match(low)
    if not start or not re.search(r"\bthen\b|\b(?:halve|half|double|triple|treble|square) (?:it|that|the)", low):
        return None
    value, at, steps = float(start[1]), start.end(), [say(float(start[1]))]
    while at < len(low):
        if not (step := _STEP.match(low, at)):
            return None
        value, shown = _stepped(value, step)
        if value is None:
            return None
        steps.append(f"{shown} = {say(value)}")
        at = step.end()
    if len(steps) < 2:
        return None
    return f"**{say(value)}**. Step by step: {steps[0]} {', '.join(steps[1:])}."


def _stepped(value: float, step: re.Match) -> tuple[float | None, str]:
    if act := step["act"]:
        sign = _OPS[act]
        made = value / 2 if sign == "÷2" else value * value if sign == "²" else value * float(sign[1])
        return made, {"÷2": "÷ 2", "×2": "× 2", "×3": "× 3", "²": "squared"}[sign]
    op, n = step["op"], float(step["n"])
    sign = _OPS.get(op) or ("÷" if op.startswith(("div", "over", "/")) else "×")
    if sign == "÷" and not n:
        return None, ""
    made = value + n if sign == "+" else value - n if sign == "−" else value / n if sign == "÷" else value * n
    return made, f"{sign} {say(n)}"


_HOW_LONG_AT = re.compile(
    rf"\b{N} (?P<a>[a-z]+?)s? (?:a|an|per|each|every) (?P<per>second|minute|hour|day|week|month)\b")


def _at_rate(low: str) -> str | None:
    """"at 30 pages an hour how long will 240 pages take"."""
    rate = _HOW_LONG_AT.search(low)
    if not rate or not re.search(r"\bhow (?:long|many (?:seconds|minutes|hours|days|weeks|months))\b", low):
        return None
    rest = low[:rate.start()] + " | " + low[rate.end():]
    job = re.search(rf"\b{N}[ -](?P<b>[a-z]+?)(?:s\b|\b)", rest)
    if not job or len(figures(rest)) != 1 or not float(rate[1]):
        return None
    thing, held = rate["a"], job["b"]
    if not (held == thing or thing == "page" and held == "page"):
        return None
    periods, per = float(job[1]) / float(rate[1]), rate["per"]
    asked = re.search(r"\bhow many (second|minute|hour|day|week|month)s\b", low)
    if asked and asked[1] != per:
        return None
    long = lasting(periods * 60) if per == "hour" else plural(periods, per)
    return f"**{long}**. {say(float(job[1]))} ÷ {say(float(rate[1]))} {thing}s a{'n' if per == 'hour' else ''} {per}."


def _interest(low: str) -> str | None:
    """"how much interest do i pay on 6000 at 4% for 2 years": the amount, the rate and the time are all there, whoever pays it."""
    return composer_maths_figures.interest(low) if len(figures(low)) == 3 else None


_READERS = (kitchen.answer, when.answer)
_SUMS = (_interest, _twice_off, _tip_split, _with_vat, _changed, _between_two, _fuel, _better_deal, _unit_price, _pay, _average, _both_ways, _pace, _moving,
         _two_numbers, _triangle, _run_of_numbers, _chain, _at_rate)
#: Asks that are a thing to do in the app, or words to be written, whatever figures they hold.
_NOT_A_SUM = re.compile(r"\b(?:remind\w*|notes?|notebook|shopping list|to[- ]do|calendar)\b|^(?:please |can you )*(?:turn|rewrite|reword|write|summari[sz]e|proofread|translate|tidy|draft|format|make (?:this|these|a))\b")


#: What the app's calculator reads whole (`utilities`): said there, with the way it was read, and not a second time here.
_CALCULATORS = frozenset({"units", "dates", "clock", "clock_swap"})


def calculators(question: str) -> bool:
    return utilities.kind_of(question) in _CALCULATORS


def answer(request: Request, today: datetime.date) -> str | None:
    low = said(request.raw)
    if len(low) > 300 or _NOT_A_SUM.search(low):
        return None
    try:
        for reader in _READERS:
            if made := reader(low, today):
                return made
        return next((made for reader in _SUMS if (made := reader(low))), None)
    except (ZeroDivisionError, OverflowError, ValueError):
        return None
