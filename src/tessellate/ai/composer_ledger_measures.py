"""A measure said first and the unit asked after, a length of time laid against a clock or a date, a clock asked
about in another city: "im 5 foot 11 and the form wants it in cm".

One amount, one thing wanted. A second figure that has no place means no answer."""

from __future__ import annotations

import datetime
import re

from tessellate.ai import composer_figures_when as when, composer_ledger_asks, utilities
from tessellate.ai.composer_figures_words import N, lasting, plural, say, said
from tessellate.ai.composer_story_sums import in_decimals
from tessellate.core.calendar_words import MONTHS

_N = N[1:-1]  # the figure, with no group of its own
#: A unit as people spell it, to the calculator's name for it. "in" is left out: it is nearly always the word.
_UNITS = {
    r"cms?|centi ?met(?:re|er)s?": "cm", r"inch(?:es)?": "in", r"feet|foot|ft": "ft", r"kms?|kilo ?met(?:re|er)s?": "km", r"miles?": "mi",
    r"met(?:re|er)s?": "m", r"yards?": "yd", r"ounces?|oz": "oz", r"pounds?|lbs?": "lb", r"kgs?|kilos?|kilograms?": "kg", r"grams?|g": "g",
    r"stones?": "stone", r"pints?": "pint", r"cups?": "cup", r"table ?spoons?|tbsps?": "tbsp", r"tea ?spoons?|tsps?": "tsp", r"lit(?:re|er)s?|l": "l", r"ml|millilit(?:re|er)s?": "ml",
    r"kmh|km/h|kph": "kmh", r"mph": "mph", r"celsius|celcius|celsuis|centigrade": "c", r"fahrenheit|farenheit|farhenheit|fahrenheight|farenheight|ferenheit": "f",
}
_UNIT = "|".join(_UNITS)
_PARTS = re.compile(rf"(?<![\d.£])(?P<a>{_N}) ?(?:(?P<big>foot|feet|ft|') ?(?P<b>\d+)(?: ?(?:inches|inch|\"|in\b(?! (?:cm|m|metres?|centi)))(?!\w))?|(?P<st>stones?) (?P<lb>\d+)(?: (?:pounds|lbs?))?(?![\w.]))")
_AMOUNT = re.compile(rf"(?<![\d.£:])(?P<n>{_N}) ?(?:(?:(?:°|degrees?) ?)?(?P<unit>{_UNIT})|(?P<deg>°|degrees?)(?: ?(?P<scale>c|f)\b)?)(?![\w])")
_ASKED = re.compile(r"\?|\b(?:what|whats|how|pls|please|convert|wants?|need\w*)\b|\bdo i set\b|\bbut (?:my|the|our) (?:oven|cooker)\b")
_PRICE = re.compile(r"£|\b(?:quid|cost\w*|spent|price|pay\w*|save[ds]?|sav\w*)\b")


def _unit_of(word: str) -> str:
    return next(name for pattern, name in _UNITS.items() if re.fullmatch(pattern, word))


def _amount(low: str) -> tuple[float, str, str, str] | None:
    """(the figure, its unit, how it was said, the words left); None unless the ask holds exactly one measure."""
    low = re.sub(r"\bmiles (?:per|an) hour\b", "mph", re.sub(r"\b(?:km|kilomet(?:re|er)s?) (?:per|an) hour\b", "kmh", low))
    if parts := _PARTS.search(low):
        rest = low[:parts.start()] + " | " + low[parts.end():]
        if parts["st"]:
            value, unit, shown = float(parts["a"]) * 14 + float(parts["lb"]), "lb", f"{parts['a']} stone {parts['lb']}"
        else:
            value, unit, shown = float(parts["a"]) * 12 + float(parts["b"]), "in", f"{parts['a']} ft {parts['b']}"
        return (value, unit, shown, rest) if not re.search(r"\d", rest) else None
    found = list(_AMOUNT.finditer(low))
    if len(found) != 1:
        return None
    one = found[0]
    rest = low[:one.start()] + " | " + low[one.end():]
    if re.search(r"\d", rest):
        return None
    unit = one["scale"] or "" if one["deg"] else _unit_of(one["unit"])
    return float(one["n"]), unit, one["n"], rest


def _targets(rest: str) -> set[str]:
    named = {_unit_of(word) for word in re.findall(rf"(?<![\w'])(?:{_UNIT})(?!\w)", rest) if len(word) > 1}
    return named | set(re.findall(r"\b(?:in|to|into) ([cf])\b", rest))


def _bare_heat(low: str) -> tuple[float, str, str, str] | None:
    """"recipe says 180 but my cooker is in farenheit": the oven's number is in the other scale."""
    figures = re.findall(_N, low)
    if len(figures) != 1 or not re.search(r"\b(?:oven|cooker|recipe|bake|roast|degrees?)\b", low):
        return None
    wanted = _targets(low) & {"c", "f"}
    if len(wanted) != 1:
        return None
    value, to = float(figures[0]), wanted.pop()
    if to == "f" and value > 260 or to == "c" and value < 200:
        return None
    return value, "c" if to == "f" else "f", figures[0], f" {'fahrenheit' if to == 'f' else 'celsius'} "


def _heat(value: float, source: str, target: str) -> str:
    names = {"c": "°C", "f": "°F"}
    result = utilities._temperature(value, names[source], names[target])  # noqa: SLF001
    steps = f"{say(value)} × 9 ÷ 5 + 32" if target == "f" else f"({say(value)} − 32) × 5 ÷ 9"
    return f"**About {say(round(result))} {names[target]}**. {steps} = {say(round(result, 1))}."


def _converted(low: str, typed: str) -> str | None:
    if not _ASKED.search(typed):  # "pls" is a way of asking, and is gone from `low`
        return None
    found = _amount(low)
    if found is None or not found[1]:
        found = _bare_heat(low)
    if found is None:
        return None
    value, source, shown, rest = found
    targets = _targets(rest) - {source}
    if source == "lb" and "stone" in shown:
        targets -= {"stone"}
    if len(targets) != 1:
        return None
    target = targets.pop()
    if source in ("c", "f") or target in ("c", "f"):
        return _heat(value, source, target) if {source, target} == {"c", "f"} else None
    return None if target == "lb" and _PRICE.search(low) else _sized(value, source, target, shown)


def _sized(value: float, source: str, target: str, shown: str) -> str | None:
    if target == "pint":
        a = utilities.UNITS[source]
        if a[0] != "volume":
            return None
        uk, us = (value * a[1] / utilities.UNITS[name][1] for name in ("uk pint", "pint"))
        return f"**About {say(round(uk, 1))} UK pints** ({say(round(us, 1))} US pints), from {shown} {a[2]}."
    a, b = utilities.UNITS[source], utilities.UNITS[target]
    if target == "cup" and a[0] == "volume":
        us, metric = value * a[1] / b[1], value * a[1] / 250 / utilities.UNITS["ml"][1]
        return f"**About {plural(round(us, 2), 'US cup')}** ({plural(round(metric, 2), 'metric cup')} of 250 ml), from {shown} {a[2]}."
    if a[0] != b[0]:
        return None
    result = value * a[1] / b[1]
    factor = a[1] / b[1]
    one = utilities._one(1, a[2])  # noqa: SLF001
    name = utilities._one(round(result, 1), b[2])  # noqa: SLF001
    given = shown if "ft" in shown or "stone" in shown else f"{shown} {utilities._one(value, a[2])}"  # noqa: SLF001
    steps = f"{given} is {say(value)} {a[2]}, and " if given != f"{say(value)} {utilities._one(value, a[2])}" else ""  # noqa: SLF001
    places = 1 if abs(result) >= 1 else 3
    return f"**About {say(round(result, places)) if places == 1 else f'{result:.3g}'} {name}**. {steps}1 {one} is {factor:,.5g} {utilities._one(factor, b[2])}."  # noqa: SLF001


# --- a length of time -------------------------------------------------------------------------

_SPAN = rf"(?<![\d.:])(?:(?P<h>{_N})[ -]?(?:hours?|hrs?)\b(?: (?:and )?(?P<m>\d+)(?: ?(?:minutes?|mins?)\b|(?![\d:.]| ?(?:am|pm|hours?|hrs?)\b)))?|(?P<only>{_N})[ -]?(?:minutes?|mins?)\b)"


def _took(found: re.Match) -> int:
    return round(float(found["h"] or 0) * 60 + float(found["m"] or found["only"] or 0))


def _fitting(low: str) -> str | None:
    """"3 hrs 25 mins, how many minutes, would it fit on a 4 hour recording"."""
    spans = list(re.finditer(_SPAN, low))
    fit = re.search(r"\bfits?\b(?: (?:on|onto|in|into))?(?: (?:a|an|the|my))?", low)
    minutes = re.search(r"\bhow many min\w*\b", low)
    rest = low
    for span in spans:
        rest = rest.replace(span[0], " ", 1)
    if not spans or not (fit or minutes) or re.search(r"\d", rest):
        return None
    if fit:
        return _room_for(spans, fit.start(), bool(minutes))
    if len(spans) == 1:
        return f"**{plural(_took(spans[0]), 'minute')}**. {spans[0][0]} at 60 minutes an hour."
    if not all(low[span.end():].startswith(" on ") for span in spans):  # "3 hours on this and 2 on that" adds up
        return None
    total = sum(_took(span) for span in spans)
    return f"**{plural(total, 'minute')}**. {' + '.join(str(_took(span)) for span in spans)} = {total}."


def _room_for(spans: list[re.Match], fit: int, minutes: bool) -> str | None:
    """The first length said against the second, which is what it has to go in."""
    if len(spans) != 2 or not spans[0].start() <= fit <= spans[1].start():
        return None
    took, room = _took(spans[0]), _took(spans[1])
    spare = room - took
    lead = f"{plural(took, 'minute')}, and " if minutes else ""
    if spare < 0:
        return f"**{lead}{'no' if lead else 'No'}, it does not fit**. It runs {plural(-spare, 'minute')} over the {plural(room, 'minute')}."
    return f"**{lead}{'yes' if lead else 'Yes'}, it fits**, with {plural(spare, 'minute')} to spare out of {room}."


# --- a start and how long it takes ---------------------------------------------------------------

_STARTS = re.compile(r"\b(?:start\w*|begin\w*|put\b[^.,?]{0,30}?\b(?:in|on)|goes? (?:in|on)|sets? off|leav\w*|kicks? off|takes? off|departs?)\b[^.,?\d]{0,30}?\bat (?P<h>\d{1,2})(?:[:.](?P<m>\d\d))? ?(?P<half>am|pm)?(?![\w:])")


_WHEN_DONE = re.compile(r"\bwhen\b|\bwhat time\b|\bfinish|\bdone\b|\bready\b|\bland\b|\barrive|\b(?:get|be) (?:there|home)\b")


def _finishes(low: str) -> str | None:
    """"start the washing at 22:50 and its a 2 and a half hour cycle"."""
    start, spans = _STARTS.search(low), list(re.finditer(_SPAN, low))
    if not start or len(spans) != 1 or not _WHEN_DONE.search(low):
        return None
    if re.search(r"\d", low.replace(start[0], " ", 1).replace(spans[0][0], " ", 1)):
        return None
    if int(start["h"]) > 23 or int(start["m"] or 0) > 59:
        return None
    took = _took(spans[0])
    first = f"{start['h']}{':' + start['m'] if start['m'] else ''}{start['half'] or ''}"
    shown, day = _end_said(start, took)
    return f"**{shown}**{day}. That is {first} plus {lasting(took)}."


def _end_said(start: re.Match, took: int) -> tuple[str, str]:
    """The finishing time, written as the start was (am and pm, a 24-hour clock, or bare), and "the next day"."""
    hour = int(start["h"])
    if start["half"]:
        hour = hour % 12 + 12 * (start["half"] == "pm")
    end = hour * 60 + int(start["m"] or 0) + took
    day = ", the next day" if end >= 1440 else ""
    h, m = divmod(end % 1440, 60)
    if start["half"]:
        return f"{h % 12 or 12}:{m:02d}{'pm' if h >= 12 else 'am'}", day
    if hour > 12 or start["h"].startswith("0"):
        return f"{h:02d}:{m:02d}", day
    return f"{(h - 1) % 12 + 1}:{m:02d}", ""


# --- so many days from a date ---------------------------------------------------------------------

_MONTHS = tuple(m.lower() for m in MONTHS[-12:])
_MONTH = "|".join(f"{m[:3]}(?:{m[3:]})?" for m in _MONTHS)
_DATE = rf"(?:(?P<d>\d{{1,2}})(?:st|nd|rd|th)?(?: of)? (?P<mon>{_MONTH})|(?P<mon2>{_MONTH}) (?P<d2>\d{{1,2}})(?:st|nd|rd|th)?),? (?P<y>20\d\d)"
_AFTER = re.compile(rf"(?<![\d.])(?P<n>\d{{1,4}}) ?-?(?P<unit>day|week)s?\b(?: (?:from|after|starting)(?: (?:the|on))?) {_DATE}")


def _days_on(low: str) -> str | None:
    """"the warranty is 90 days from 2nd april 2027, so when does it run out"."""
    found = _AFTER.search(low)
    if not found or not re.search(r"\bwhen\b|\bwhat (?:date|day)\b", low) or re.search(r"\d", low[:found.start()] + low[found.end():]):
        return None
    month = next(i for i, m in enumerate(_MONTHS, 1) if m.startswith((found["mon"] or found["mon2"])[:3]))
    try:
        start = datetime.date(int(found["y"]), month, int(found["d"] or found["d2"]))
        end = start + datetime.timedelta(days=int(found["n"]) * (7 if found["unit"] == "week" else 1))
    except (ValueError, OverflowError):
        return None
    name = lambda day: f"{day.day} {_MONTHS[day.month - 1].title()} {day.year}"  # noqa: E731
    return f"**{name(end)}**. {name(start)} plus {plural(int(found['n']), found['unit'])}."


# --- a clock time in one city, asked in another ------------------------------------------------------


def _clocks(low: str) -> str:
    """"quarter to 4 in the afternoon" as 3:45pm."""
    low = re.sub(r"\b(?:a )?quarter to (\d{1,2})\b", lambda m: f"{(int(m[1]) - 2) % 12 + 1}:45", low)
    low = re.sub(r"\b(?:a )?(quarter|half) past (\d{1,2})\b", lambda m: f"{m[2]}:{'15' if m[1] == 'quarter' else '30'}", low)
    low = re.sub(r"(\d{1,2}(?::\d\d)?) (?:o'?clock )?in the (morning|afternoon|evening)", lambda m: f"{m[1]}{'am' if m[2] == 'morning' else 'pm'}", low)
    return re.sub(r"\b(?:noon|midday)\b", "12:00pm", low)


def _places(low: str) -> list[tuple[int, str]]:
    """(where, name) of each city said after "in", in the clock's own spelling and no nearer guess."""
    made = []
    for found in re.finditer(r"\bin (?=([a-z]+)( [a-z]+)?)", low):
        for name in (found[1] + (found[2] or ""), found[1]):
            if utilities.place_name_for(name) == name and len(name) > 2:
                made.append((found.start(), name))
                break
    return made


def _elsewhere(low: str, today: datetime.date) -> str | None:
    low = _clocks(low)
    asked = re.search(r"\b(?:what(?:'s|s| is)? (?:the )?time|what time)\b", low)
    at, places = _only_time(low), _places(low)
    if not asked or at is None or len({name for _, name in places}) != 2:
        return None
    there = next((name for spot, name in places if spot > asked.start()), "")
    here = next((name for _, name in places if name != there), "")
    return when._swapped((at, "12"), here, there, today) if there else None  # noqa: SLF001


def _only_time(low: str) -> int | None:
    """Minutes past midnight of the one clock time said, when it holds every figure in the ask."""
    times = re.findall(r"(?<![\d.:])(\d{1,2})(?::(\d\d))? ?(am|pm)\b|(?<![\d.:])(\d{1,2}):(\d\d)(?![\d:])", low)
    if len(times) != 1 or len(re.findall(r"\d+", low)) != len([g for g in times[0] if g.isdigit()]):
        return None
    hour, minute, half, hour24, minute24 = times[0]
    at = (int(hour) % 12 + 12 * (half == "pm")) * 60 + int(minute or 0) if half else int(hour24) * 60 + int(minute24)
    return at if at < 1440 else None


# --- so many of one unit in another ---------------------------------------------------------------

#: Distances people name by the race.
_RACES = ((r"\b(?:a |an )?half[- ]marathon\b", "21.0975 km"), (r"\b(?:a |an )?marathon\b", "42.195 km"), (r"\b(\d+) ?k\b(?! steps)", r"\1 km"),
          (r"\b(?:a )?(?:uk|british|imperial) pint\b|\ba pint\b(?=.*\b(?:uk|britain|england)\b)", "1 uk pint"))
_AROUND = r"^(?:(?:so|ok|okay|hey|and|then|quick one|can you|could you|tell me|what(?:'s| is)|whats|evaluate|calculate|convert|work out|how (?:tall|long|high|big|far|heavy|much) is)[ ,:]+)+|(?:[ ,]+(?:roughly|please|pls|then|exactly|again|how much is (?:that|it)|in the (?:uk|us)))+$|(?<= )of (?:beer|milk|water|juice)\b"
#: "how many ml in 3/4 cup" is 3/4 cup in ml.
_HOW_MANY_IN = re.compile(r"^how (?:many|much) (?P<to>[a-z]+(?: (?!are\b|is\b|there\b|in\b)[a-z]+)?) (?:(?:(?:are |is )?(?:there )?in)|is|are|makes?) (?P<of>.+)$")
_HOW_FAR = re.compile(r"^(?P<of>.+?),? how (?:many|much) (?P<to>[a-z]+(?: [a-z]+)?) (?:is|are) (?:that|it|this)$")


def _plainly(low: str) -> str:
    """The ask as the calculator writes it: "<figure> <unit> in <unit>", or as near as it gets."""
    low = low.strip(" ?.!").strip()
    for pattern, put in _RACES:  # before "in the uk" is taken for talk round the ask
        low = re.sub(pattern, put, low)
    low = in_decimals(re.sub(_AROUND, "", low).strip())
    if found := _HOW_MANY_IN.match(low) or _HOW_FAR.match(low):
        low = f"{found['of']} in {found['to']}"
    low = re.sub(r"^an? (?=\d)", "", low)
    low = re.sub(r"^an? (?=[a-z]+ (?:in|to|into) )", "1 ", low)
    low = re.sub(r" (?:run|ride|race|walk|drive|journey)(?= (?:in|to|into) )", "", low)
    return re.sub(r"(\d) ?(?:ft|foot|feet|') ?(\d+)(?: ?(?:inches|inch|\"|in)(?= (?:to|in|into) ))?(?= (?:to|in|into) )", r"\1 ft \2 in", low)


def _of_a_unit(low: str) -> str | None:
    """"3/4 cup in ml", "how many seconds are there in a week", "how many miles is a 10k run"."""
    if re.search(r"\bsticks? of butter\b", low) and (tablespoons := re.search(r"\bhow many (?:tablespoons|tbsp)\b", low)):
        if not re.search(r"\d", low.replace(tablespoons[0], "")):
            return "**8 tablespoons** in a US stick of butter, which is 113 g or half a cup."
    plain = _plainly(low)
    #: "Marathon in km" is not "42.195 km in km": the race's length is what is asked.
    if (race := re.search(r"\b(half[- ])?marathon\b", low)) and re.fullmatch(r"[\d.]+ km (?:in|to|into) (?:km|kms|kilomet(?:re|er)s?)", plain):
        km, miles = ("21.1", "13.1") if race[1] else ("42.195", "26.2")
        return f"**A {'half ' if race[1] else ''}marathon is {km} km**, about {miles} miles."
    if not re.fullmatch(r"[\d.]+ (?:[a-z]+ )?(?:[a-z]+|ft \d+ in) (?:in|to|into) [a-z]+(?: [a-z]+)?", plain):
        return None
    made = utilities.answer(plain)
    return made[0][1] if made and made[0][0] == "computed" else None


def answer(question: str, today: datetime.date) -> str | None:
    lower = question.lower().replace("\u2019", "'")
    if made := _of_a_unit(lower) or composer_ledger_asks.ends(lower.strip(" ?.!")):
        return made
    low = said(question)
    if not re.search(r"\d|\b(?:noon|midday)\b", low):
        return None
    if made := composer_ledger_asks.answer(low, today):
        return made
    return _elsewhere(low, today) or _finishes(low) or _fitting(low) or _days_on(low) or _converted(low, question.lower())
