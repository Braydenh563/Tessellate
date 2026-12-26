"""Sums told as a story: "a shirt costs 40 and is 25% off, what do I pay" (L-chat-8402). Each reads one kind of sentence,
shows the one line of working, and is None when the words do not fit it exactly."""

from __future__ import annotations

import re

from tessellate.ai.composer_request import Request
from tessellate.ai.realise import join_items

_WORDS = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())} | {"twenty": "20", "thirty": "30", "fifty": "50", "hundred": "100"}
_N = r"(?:[$£€]\s?)?(\d[\d,]*(?:\.\d+)?)"
_ASKS = re.compile(r"\bhow (?:many|much|long|far|fast)\b|\bwhat(?:'?s| is| do| will| would| does)?\b|\bwhen\b|\bleft\b|\btotal\b|\b(?:split|share|divide|round)\b", re.I)


def _num(text: str) -> float:
    return float(text.replace(",", ""))


def _say(value: float) -> str:
    return f"{round(value, 2):,.2f}".rstrip("0").rstrip(".")


def _money(low: str, value: float) -> str:
    sign = next((s for s in "$£€" if s in low), "")
    return f"{sign}{value:,.2f}" if sign and value % 1 else f"{sign}{_say(value)}"


def _figures(low: str) -> str:
    """Number words as digits: "three boxes" is "3 boxes"."""
    low = re.sub(rf"\b({'|'.join(_WORDS)})\b", lambda m: _WORDS[m[1]], low)
    low = re.sub(r"\b(?:an|1) (hour|day|mile|cup) and a half\b", r"1.5 \1s", low)
    return re.sub(r"\b(\d+) and a half\b", r"\1.5", low)


# --- gained and lost -------------------------------------------------------------------------

_LOSES = r"(?:gives? away|gave away|gives?|gave|loses?|lost|eats?|ate|spends?|spent|sells?|sold|uses?|used|takes? away|took away|breaks?|broke|drops?|dropped|fly away|flew away|leave|left|get off|got off|removes?|removed|drinks?|drank)"
_GAINS = r"(?:gets?|got|buys?|bought|finds?|found|receives?|received|wins?|won|adds?|added|picks?|picked|gain(?:s|ed)?|is given|am given|was given|earns?|earned|get on|got on|join|joined|arrive|arrived|saves?|saved|bakes?|baked|makes?|made)"
_START = re.compile(rf"\b(?:has|have|had|got|start(?:s|ed)? with|there (?:are|were|is)|contains?|holds?|with)\s+{_N}\b", re.I)
_CHANGE = re.compile(rf"\b(?:(?P<less>{_LOSES})|(?P<more>{_GAINS}))\s+(?:\w+ )?{_N}\b(?:\s+more)?|\b{_N}(?: more)? (?:\w+ )?(?:(?P<less2>{_LOSES})|(?P<more2>{_GAINS}))\b", re.I)


def _kept(low: str) -> str | None:
    start = _START.search(low)
    if not start or not re.search(r"\bhow (?:many|much)\b|\bleft\b|\btotal\b", low) or re.search(r"%|percent|\beach\b|\bper\b", low):
        return None
    total, shown = _num(start[1]), start[1]
    changes = list(_CHANGE.finditer(low, start.end()))
    if not changes or len(re.findall(r"\d[\d,.]*", low)) != len(changes) + 1:
        return None
    for change in changes:
        size = change[3] or change[4]
        less = change["less"] or change["less2"]
        total += -_num(size) if less else _num(size)
        shown += f" {'−' if less else '+'} {size}"
    return f"**{_say(total)}**. {shown} = {_say(total)}." if total >= 0 else None


# --- so many of so much ------------------------------------------------------------------------

_EACH = (
    re.compile(rf"{_N} (?:\w+ ){{1,2}}(?:with|of|containing|holding|has|have|contain|hold|cost|costs|at|weigh|weighs|and each \w+ (?:has|holds|costs))\s+{_N}(?: \w+)?(?: \w+)? (?:each|in each|apiece|every one|per \w+)\b", re.I),
    re.compile(rf"\b(?:each|every) \w+ (?:has|holds|contains|costs|weighs|takes)\s+{_N}\b.*?\b(?:in|for|are there in|do)\s+{_N}\b", re.I),
    re.compile(rf"\b(?:earn|make|get|am paid|get paid|paid|charge|pay|costs?)\s+{_N}(?: \w+)? (?:an|a|per|each|every) (?:hour|day|week|month|shift|night|person|ticket|item|kilo|kg)\b.*?{_N}\b", re.I),
)


def _times(low: str) -> str | None:
    found = next((m for pattern in _EACH if (m := pattern.search(low))), None)
    if not found or len(re.findall(r"\d[\d,.]*", low)) != 2 or "%" in low:
        return None
    first, second = _num(found[1]), _num(found[2])
    return f"**{_money(low, first * second)}**. {_say(first)} × {_say(second)} = {_say(first * second)}."


_SHARE = re.compile(rf"\b(?:split|share|shared|divide|divided|sharing|splitting)\s+(?:a |the |an )?(?:bill (?:of )?|total (?:of )?)?{_N}(?: \w+){{0,2}}? (?:between|among|amongst|by|with|into|equally between|evenly between)\s+{_N}\b", re.I)


#: "split a 186.40 bill four ways with a 12% tip": the whole, how many ways and the tip, in whatever order.
_SPLIT_WAYS = re.compile(rf"\b(?:split|splitting|divide|dividing|share|sharing)\b.*?{_N}.*?\b(?:(\d+) ways|(?:between|among|by) (\d+)|(\d+) (?:people|friends|of us))\b", re.I)
_TIP_OF = re.compile(r"(\d+(?:\.\d+)?)\s?(?:%|percent|per cent)(?: \w+)? (?:tip|service|gratuity)|(?:tip|service) (?:of |at )?(\d+(?:\.\d+)?)\s?(?:%|percent)", re.I)


def _split_bill(low: str) -> str | None:
    found, tip = _SPLIT_WAYS.search(low), _TIP_OF.search(low)
    ways = next((_num(g) for g in found.groups()[1:] if g), 0) if found else 0
    if not ways or not tip and len(re.findall(r"\d[\d,.]*", low)) != 2:
        return None
    rate = _num(next(g for g in tip.groups() if g)) if tip else 0
    bill = _num(found[1])
    whole = bill * (1 + rate / 100)
    sign = next((s for s in "$£€" if s in low), "")
    working = f"{_say(bill)} plus {_say(rate)}% is {whole:,.2f}, and " if rate else ""
    if not (sign or rate):  # 90 between 4 may be sweets: 22.5, not 22.50
        return f"**{_say(whole / ways)} each**. {_say(whole)} ÷ {_say(ways)} = {_say(whole / ways)}."
    return f"**{sign}{whole / ways:,.2f} each**. {working}{whole:,.2f} ÷ {_say(ways)} = {whole / ways:,.2f}."


_PART = r"(\d+/\d+|half|(?:a|1|2|3) (?:half|thirds?|quarters?|fifths?|sixths?|eighths?|tenths?))"
_PARTS = {"half": 2, "third": 3, "quarter": 4, "fifth": 5, "sixth": 6, "eighth": 8, "tenth": 10}
_PART_GONE = re.compile(rf"\b{_PART} of (?:a|an|the|my) (?P<what>\w+).*?\b(?:ate|eat|eats|gave(?: away)?|used?|drank|spent|lost|sold|took) {_PART} of (?:it|that|what|the rest|them|the remaining)\b", re.I)


def _fraction(said: str):  # noqa: ANN202
    from fractions import Fraction

    if "/" in said:
        top, under = said.split("/")
        return Fraction(int(top), int(under)) if int(under) else None
    first, _, name = said.rpartition(" ")
    return Fraction(int(first) if first.isdigit() else 1, _PARTS[name.rstrip("s") if name != "half" else name])


def _part_left(low: str) -> str | None:
    """A part of a part: "3/4 of a pizza and ate a third of what was there"."""
    found = _PART_GONE.search(low)
    if not found or not re.search(r"\bleft\b|\bremain", low):
        return None
    had, gone = _fraction(found[1]), _fraction(found[3])
    if not had or gone is None or gone > 1:
        return None
    left = had * (1 - gone)
    return f"**{left}** of the {found['what']}. Taking {gone} of it leaves {1 - gone}, and {1 - gone} of {had} is {left}."


#: "if i put 200 a month away how long to save 5000", either way round.
_SAVE_UP = re.compile(rf"{_N}\s+(?:a|per|each|every) (week|month|fortnight|day|year)\b(?:(?!{_N}).)*?\b(?:save|reach|get(?: to)?|have|make|hit)\b(?: up)?(?: to| for)?\s*{_N}|\b(?:save|reach|get(?: to)?|have|make|hit)\b(?: up)?(?: to| for)?\s+{_N}(?:(?!{_N}).)*?\s{_N}\s+(?:a|per|each|every) (week|month|fortnight|day|year)\b", re.I)


def _saved_up(low: str) -> str | None:
    found = _SAVE_UP.search(low)
    if not found or not re.search(r"\bhow (?:long|many)\b|\bwhen\b", low):
        return None
    groups = [g for g in found.groups() if g]
    figures, each = [_num(g) for g in groups if g[0].isdigit()], next(g for g in groups if g.isalpha())
    if len(figures) != 2:
        return None
    put, goal = figures if found[1] else figures[::-1]
    if not put:
        return None
    times = -(-goal // put)
    years = f", which is {_span_of(int(times))}" if each == "month" and times > 12 else ""
    return f"**{_say(times)} {each}{'s' * (times != 1)}**{years}. {_say(goal)} ÷ {_say(put)} = {_say(goal / put)}. Interest would shorten it a little."


def _span_of(months: int) -> str:
    years, rest = divmod(months, 12)
    return f"{years} year{'s' * (years != 1)}" + (f" and {rest} month{'s' * (rest != 1)}" if rest else "")


_GREW = re.compile(rf"\b(?:from|was) {_N}\b.*?\b(?:to|now|is) {_N}\b", re.I)


def _by_what_percent(low: str) -> str | None:
    """"pay went up from 25 to 28, what percentage increase is that"."""
    found = _GREW.search(low)
    if not found or not re.search(r"\bper ?cent|%", low) or len(re.findall(r"\d[\d,.]*", low)) != 2 or not _num(found[1]):
        return None
    old, new = _num(found[1]), _num(found[2])
    change = (new - old) / old * 100
    return f"**{_say(abs(change))}% {'more' if change >= 0 else 'less'}**. The change is {_say(abs(new - old))}, and {_say(abs(new - old))} ÷ {_say(old)} = {_say(abs(change))}%."


_SO_MANY = re.compile(rf"\b{_N} (?P<what>[a-z]+)(?: \w+)? (?:costs?|weighs?|takes?|are|for|make|serve|need) {_N}\b.*?\bhow (?:much|many|long)\b.*?\b{_N}\b", re.I)


def _at_that_rate(low: str) -> str | None:
    """"5 shirts cost 85, how much do 8 cost": one, then as many as were asked for."""
    found = _SO_MANY.search(low)
    if not found or len(re.findall(r"\d[\d,.]*", low)) != 3 or not _num(found[1]) or re.search(r"\btakes? |%", low):
        return None
    one = _num(found[3]) / _num(found[1])
    whole = one * _num(found[4])
    return f"**{_money(low, whole)}**. One is {_say(_num(found[3]))} ÷ {_say(_num(found[1]))} = {_say(one)}, so {_say(_num(found[4]))} come to {_say(whole)}."


#: "takes 2.5 hours and i start at 4, when is it done".
_ENDS = re.compile(r"(?P<n>\d+(?:\.\d+)?) (?P<unit>hours?|hrs?|minutes?|mins?)\b(?: and (?P<more>\d+) (?:minutes?|mins?))?.*?\b(?:start(?:s|ing)?|begin|leave|put it in|goes in|go in)\b.*?\bat (?P<h>\d{1,2})(?:[:.](?P<m>\d\d))? ?(?P<half>am|pm)?\b", re.I)


def _ends_at(low: str) -> str | None:
    found = _ENDS.search(low)
    if not found or not re.search(r"\bwhen\b|\bwhat time\b|\bfinish|\bdone\b|\bready\b", low):
        return None
    took = _num(found["n"]) * (60 if found["unit"].startswith("h") else 1) + int(found["more"] or 0)
    start = int(found["h"]) % 24 * 60 + int(found["m"] or 0)
    if found["half"] and int(found["h"]) <= 12:
        start = int(found["h"]) % 12 * 60 + int(found["m"] or 0) + (720 if found["half"].lower() == "pm" else 0)
    end = int(start + took) % 1440
    began = f"{found['h']}{':' + found['m'] if found['m'] else ''}{' ' + found['half'] if found['half'] else ''}"
    return f"**{_clock(end, start, bool(found['half']))}**. That is {began} plus {_lasting(int(took))}."


def _clock(end: int, start: int, half: bool) -> str:
    """Minutes of the day as a time, written as the start was: with am and pm, on a 24-hour clock, or bare."""
    if half:
        return f"{(end // 60) % 12 or 12}:{end % 60:02d} {'pm' if end >= 720 else 'am'}"
    return f"{end // 60 if start >= 780 else (end // 60 - 1) % 12 + 1}:{end % 60:02d}"


def _lasting(took: int) -> str:
    hours, minutes = divmod(took, 60)
    return " and ".join(p for p in (f"{hours} hour{'s' * (hours != 1)}" if hours else "", f"{minutes} minutes" if minutes else "") if p)


#: Grams in one level US cup, for the things people ask about.
_CUPS = {"plain flour": 125, "all purpose flour": 125, "flour": 125, "bread flour": 127, "strong flour": 127, "strong white flour": 127, "wholemeal flour": 113, "whole wheat flour": 113, "cake flour": 114, "self raising flour": 125, "self rising flour": 125, "white sugar": 200, "granulated sugar": 200, "sugar": 200, "caster sugar": 200, "superfine sugar": 200, "brown sugar": 213, "light brown sugar": 213, "dark brown sugar": 213, "icing sugar": 120, "powdered sugar": 120, "confectioners sugar": 120, "butter": 227, "vegetable oil": 218, "oil": 218, "canola oil": 218, "olive oil": 216, "water": 240, "milk": 245, "whole milk": 245, "cream": 238, "heavy cream": 238, "double cream": 238, "thickened cream": 238, "yoghurt": 245, "yogurt": 245, "sour cream": 230, "soured cream": 230, "honey": 340, "maple syrup": 312, "golden syrup": 340, "molasses": 337, "treacle": 337, "cocoa powder": 85, "cocoa": 85, "rolled oats": 90, "oats": 90, "porridge oats": 90, "rice": 185, "white rice": 185, "uncooked rice": 185, "brown rice": 190, "cornflour": 128, "cornstarch": 128, "almond meal": 96, "almond flour": 96, "ground almonds": 96, "desiccated coconut": 112, "shredded coconut": 85, "chocolate chips": 170, "choc chips": 170, "raisins": 150, "sultanas": 150, "walnuts": 120, "chopped walnuts": 120, "almonds": 143, "whole almonds": 143, "peanuts": 145, "cashews": 130, "pecans": 110, "chopped pecans": 110, "peanut butter": 258, "grated parmesan": 100, "parmesan": 100, "grated cheddar": 113, "grated cheese": 113, "shredded cheese": 113, "ricotta": 225, "cream cheese": 232, "breadcrumbs": 108, "dry breadcrumbs": 108, "fresh breadcrumbs": 60, "panko": 50, "panko breadcrumbs": 50, "cornmeal": 173, "polenta": 173, "semolina": 180, "couscous": 175, "quinoa": 170, "barley": 200, "pearl barley": 200, "lentils": 192, "dried lentils": 192, "chickpeas": 180, "dried chickpeas": 180, "rye flour": 105, "chickpea flour": 92, "besan": 92, "gram flour": 92, "rice flour": 160, "blueberries": 148, "strawberries": 150, "chopped strawberries": 150, "raspberries": 125, "chopped onion": 150, "onion": 150, "chopped carrot": 128, "table salt": 292, "salt": 292, "jam": 322, "mayonnaise": 230, "passata": 240, "tomato paste": 262, "tomato puree": 262}
_GRAMS = re.compile(rf"{_N} ?(?:g|grams?)\b(?: of)? (?P<what>[a-z ]+?)(?:$|[?,.]| in\b| is\b| to\b)|\bcups?\b.*?{_N} ?(?:g|grams?)\b(?: of)? (?P<what2>[a-z ]+)", re.I)
_IN_CUPS = re.compile(rf"(?:{_N} )?(?P<part>half a |a |1/2 |1/4 |quarter (?:of )?a )?cups?(?: of)? (?P<what>[a-z ]+?) (?:in|to|into) (?:g|grams)\b|\bhow many (?:g|grams)\b.*?(?:{_N} |(?P<part2>half a |a |1/2 |1/4 ))?cups?(?: of)? (?P<what2>[a-z ]+)", re.I)


def _per_cup(what: str) -> tuple[str, int] | None:
    name = next((k for k in sorted(_CUPS, key=len, reverse=True) if re.search(rf"\b{k}\b", what)), "")
    return (name, _CUPS[name]) if name else None


def _flour(low: str) -> str | None:
    """Grams and cups of an everyday ingredient, each way: a cup is a space, so each thing has its own weight."""
    if "cup" not in low:
        return None
    weighed, spooned = _GRAMS.search(low), _IN_CUPS.search(low)
    said = (weighed["what"] or weighed["what2"]) if weighed else (spooned["what"] or spooned["what2"]) if spooned else ""
    if not said or (held := _per_cup(said)) is None:
        return None
    name, each = held
    return _in_cups(_num(weighed[1] or weighed[3]), name, each) if weighed else _in_grams(spooned, name, each)


def _in_cups(grams: float, name: str, each: int) -> str:
    cups = round(grams / each * 4) / 4
    whole, part = int(cups), {0.25: "1/4", 0.5: "1/2", 0.75: "3/4"}.get(cups % 1, "")
    shown = " ".join(p for p in (str(whole) if whole or not part else "", part) if p)
    return f"About **{shown} cup{'s' * (cups > 1)}**. A level US cup of {name} is about {each} g, so {_say(grams)} ÷ {each} = {_say(grams / each)}."


def _in_grams(spooned: re.Match, name: str, each: int) -> str:
    count = next((_num(g) for g in (spooned[1], spooned[4]) if g), 1.0)
    part = (spooned["part"] or spooned["part2"] or "").strip()
    count *= 0.5 if part.startswith(("half", "1/2")) else 0.25 if part.startswith(("quarter", "1/4")) else 1
    return f"About **{_say(count * each)} g**. A level US cup of {name} is about {each} g."


def _shared(low: str) -> str | None:
    found = _SHARE.search(low)
    if not found or not _num(found[2]):
        return None
    whole, parts = _num(found[1]), _num(found[2])
    said = f"**{_money(low, whole / parts)} each**. {_say(whole)} ÷ {_say(parts)} = {_say(whole / parts)}."
    if whole % 1 == 0 and parts % 1 == 0 and whole % parts and not re.search(r"[$£€]|bill|cost", low):
        said += f" If it can't be cut up, that is {int(whole // parts)} each with {int(whole % parts)} left over."
    return said


# --- prices --------------------------------------------------------------------------------------

_OFF = re.compile(r"(\d+(?:\.\d+)?)\s?(?:%|percent|per cent) (?:off|discount|cheaper|reduction|less)\b", re.I)
_UP = re.compile(r"(\d+(?:\.\d+)?)\s?(?:%|percent|per cent) (?:tax|vat|gst|more|extra|increase|rise|raise)\b|\b(?:plus|add) (\d+(?:\.\d+)?)\s?(?:%|percent)", re.I)


def _priced(low: str) -> str | None:
    off, up = _OFF.search(low), _UP.search(low)
    change = off or up
    if not change:
        return None
    rest = low[:change.start()] + " " + low[change.end():]
    price = re.findall(_N, rest)
    if len(price) != 1:
        return None
    rate, whole = _num(next(g for g in change.groups() if g)), _num(price[0])
    part = whole * rate / 100
    end = whole - part if off else whole + part
    return f"**{_money(low, end)}**. {_say(rate)}% of {_say(whole)} is {_say(part)}, and {_say(whole)} {'−' if off else '+'} {_say(part)} = {_say(end)}."


# --- going somewhere ------------------------------------------------------------------------------

_SPEED = re.compile(rf"{_N}\s?(km/h|kmh|kph|km per hour|kilometres per hour|kilometers per hour|km an hour|mph|miles per hour|miles an hour)", re.I)
_FAR = re.compile(rf"{_N}\s?(km|kilometres|kilometers|miles|mi)\b(?!\s?(?:/|per|an? ))", re.I)
_HOURS = re.compile(rf"{_N}\s?(hours?|hrs?|minutes?|mins?)\b", re.I)


def _moved(low: str) -> str | None:
    speed, hours = _SPEED.search(low), _HOURS.search(low)
    far = _FAR.search(low.replace(speed[0], " ") if speed else low)
    if speed and far and _num(speed[1]) and re.search(r"\bhow long\b|\bwhen\b|\btime\b", low):
        taken = _num(far[1]) / _num(speed[1])
        return f"**{_span(taken * 60)}**. {_say(_num(far[1]))} ÷ {_say(_num(speed[1]))} = {_say(taken)} hours."
    time = _num(hours[1]) / (60 if hours[2].lower().startswith("m") else 1) if hours else 0
    return _over(low, speed, far, time) if time else None


def _over(low: str, speed, far, time: float) -> str | None:
    """How far, or how fast, over a time given in hours."""
    if speed and re.search(r"\bhow far\b|\bdistance\b", low):
        unit = "miles" if speed[2].lower()[0] == "m" else "km"
        return f"**{_say(_num(speed[1]) * time)} {unit}**. {_say(_num(speed[1]))} × {_say(time)} hours."
    if far and not speed and re.search(r"\bhow fast\b|\bspeed\b", low):
        unit = "km/h" if far[2].lower().startswith("k") else "mph"
        return f"**{_say(_num(far[1]) / time)} {unit}** on average. {_say(_num(far[1]))} ÷ {_say(time)} hours."
    return None


def _span(minutes: float) -> str:
    hours, rest = divmod(round(minutes), 60)
    said = [f"{hours} hour{'s' * (hours != 1)}"] if hours else []
    return " ".join([*said, *([f"{rest} minute{'s' * (rest != 1)}"] if rest or not hours else [])])


# --- the clock --------------------------------------------------------------------------------------

_CLOCK = r"(\d{1,2})(?:[:.](\d{2}))?\s?(am|pm)?"
_ARRIVES = re.compile(rf"\bat {_CLOCK}\b.*?\b(?:takes?|lasts?|for|is|goes on for)\s+(?:(\d+(?:\.\d+)?) ?(?:hours?|hrs?|h)\b)?\s*(?:and )?(?:(\d+) ?(?:minutes?|mins?|m)\b)?", re.I)
_BETWEEN = re.compile(rf"\b(?:from|between) {_CLOCK} (?:to|until|till|and) {_CLOCK}(?!\w)", re.I)


def _minute(hour: str, minute: str | None, half: str | None) -> int:
    at = int(hour) % 12 + 12 * (half.lower() == "pm") if half else int(hour)
    return at * 60 + int(minute or 0)


def _clocked(low: str) -> str | None:
    found = _BETWEEN.search(low) if re.search(r"\bhow (?:long|many hours)\b", low) else None
    if found and any(found[i] for i in (2, 3, 5, 6)):
        start, end = _minute(found[1], found[2], found[3] or None), _minute(found[4], found[5], found[6] or None)
        return f"**{_span((end - start) % 1440)}**." if max(start, end) < 1440 else None
    found = _ARRIVES.search(low)
    if not found or not (found[4] or found[5]) or not re.search(r"\bwhen\b|\bwhat time\b", low):
        return None
    return _at(_minute(found[1], found[2], found[3]) + round(float(found[4] or 0) * 60) + int(found[5] or 0), bool(found[3]))


def _at(end: int, halves: bool) -> str:
    hour, minute = divmod(end % 1440, 60)
    said = f"{(hour - 1) % 12 + 1}:{minute:02d}{'pm' if hour >= 12 else 'am'}" if halves else f"{hour}:{minute:02d}"
    return f"**{said}**{', the next day' if end >= 1440 else ''}."


# --- rounding, dozens, a recipe for more ---------------------------------------------------------------

_ROUND = re.compile(r"\bround(?:ed)? (-?\d[\d,]*(?:\.\d+)?) (?:to|off to) (?:the )?(?:(\d+) (?:decimal places?|dp|d\.p\.)|(?:(\w+) (?:decimal places?|dp))|nearest (\w+))", re.I)
_NEAREST = {"whole": 0, "integer": 0, "one": 0, "unit": 0, "ten": -1, "10": -1, "hundred": -2, "100": -2, "thousand": -3, "1000": -3, "tenth": 1, "hundredth": 2, "thousandth": 3}
_RECIPE = re.compile(rf"\b(?:serves|for|feeds|makes) {_N}\b.*?\b(?:needs?|uses?|has|calls? for|takes?|requires?) {_N}\s?(\w+)?(?: of)? ?(\w+)?.*?\bfor {_N}\b", re.I)


def _rounded(low: str) -> str | None:
    from decimal import ROUND_HALF_UP, Decimal

    found = _ROUND.search(low)
    if found:
        places = int(found[2]) if found[2] else _NEAREST.get(found[4] or "", None)
        if places is None or places > 12:
            return None
        value = Decimal(found[1].replace(",", "")).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)
        return f"**{value:,f}**."
    dozen = re.search(r"\b(\d+|a|half a) dozen\b", low)
    if dozen and re.search(r"\bhow (?:much|many)\b", low):
        count = {"a": 1, "half a": 0.5}.get(dozen[1]) or int(dozen[1])
        return f"**{_say(count * 12)}**. A dozen is 12."
    return None


def _scaled(low: str) -> str | None:
    found = _RECIPE.search(low)
    if not found or not _num(found[1]):
        return None
    one, unit = _num(found[2]) / _num(found[1]), found[3] or ""
    need = one * _num(found[5])
    of = f" of {found[4]}" if found[4] and unit in ("g", "kg", "ml", "l", "cups", "cup", "tsp", "tbsp", "grams", "litres") else ""
    gap = "" if unit in ("g", "kg", "ml", "l") else " "
    return f"**{_say(need)}{gap}{unit}{of}**. {_say(_num(found[2]))} ÷ {_say(_num(found[1]))} is {_say(one)} a portion, times {_say(_num(found[5]))}."


_TIPPED = re.compile(r"(\d+(?:\.\d+)?)\s?(?:%|percent) tip (?:on|for|of) (?:a |an )?[$£€]?(\d[\d,]*(?:\.\d+)?)|tip (?:on|for) (?:a |an )?[$£€]?(\d[\d,]*(?:\.\d+)?)(?: \w+)? at (\d+(?:\.\d+)?)\s?(?:%|percent)", re.I)
_WAYS = re.compile(r"\b(?:split|shared?|divided?)\b\D{0,20}(\d+)|\b(?:between|among) (\d+)|\b(\d+) ways\b", re.I)


def _tipped(low: str) -> str | None:
    """A tip, the bill with it, and each one's part when it is split."""
    found = _TIPPED.search(low)
    if not found:
        return None
    rate, bill = (_num(found[1]), _num(found[2])) if found[1] else (_num(found[4]), _num(found[3]))
    tip = round(bill * rate / 100, 2)
    said = f"The tip is **{_money(low, tip)}**, so the bill comes to **{_money(low, bill + tip)}**."
    ways = _WAYS.search(low[found.end():])
    count = _num(next(g for g in ways.groups() if g)) if ways else 0
    return said if count < 2 else f"**{_money(low, round((bill + tip) / count, 2))} each.** {said} Split {_say(count)} ways, that is {_say(bill + tip)} ÷ {_say(count)}."


_SAVES = re.compile(rf"\b(?:sav(?:e|es|ing)|put(?:ting)? (?:away|aside)|set(?:ting)? aside|invest(?:ing)?|earn(?:s|ing)?|make|spend(?:ing)?|pay(?:ing)?)\s+{_N}(?: (?:dollars|pounds|euros|bucks))? (?:a|per|every|each) (?P<per>day|week|fortnight|month|year)\b.*?\b(?:for|in|over|after) (?:a |an )?(?P<n>\d+(?:\.\d+)?)? ?(?P<span>day|week|month|year)s?\b", re.I)
_IN_A_YEAR = {"day": 365, "week": 52, "fortnight": 26, "month": 12, "year": 1}


def _saved(low: str) -> str | None:
    """"if i save 200 a month for 3 years": so many times over, before any interest."""
    found = _SAVES.search(low)
    if not found or re.search(r"%|percent|interest|goal|\bby\b", low):
        return None
    span = _num(found["n"] or "1")
    times = 7 * span if (found["per"], found["span"]) == ("day", "week") else span * _IN_A_YEAR[found["per"]] / _IN_A_YEAR[found["span"]]
    if times < 1 or abs(times - round(times)) > 1e-9:
        return None
    total = _num(found[1]) * times
    before = " Interest would add to that." if re.search(r"\bsav|\binvest|aside|away", found[0]) else ""
    return f"**{_money(low, total)}**. {_say(times)} {found['per']}s × {found[1]} = {_say(total)}.{before}"


_WORKERS = re.compile(rf"\b{_N} (?P<who>\w+?)s? (?:can )?(?:takes?|needs?|finish\w*|build\w*|paint\w*|dig|do|complete\w*)\b.*?\b{_N} (?P<unit>minute|hour|day|week|month)s?\b.*?\bhow (?:long|many (?P=unit)s?)\b.*?\b{_N} (?P=who)s?\b", re.I)


def _worked_by(low: str) -> str | None:
    """More hands on one job: the work stays the same, so the time falls as the hands grow."""
    found = _WORKERS.search(low)
    figures = [_num(n.strip(".,")) for n in re.findall(r"\d[\d,.]*", low)]
    if not found or len(figures) != 3 or not all(figures):
        return None
    (hands, time, now), unit = figures, found["unit"]
    return f"**{_say(hands * time / now)} {unit}s**. The job is {_say(hands)} × {_say(time)} = {_say(hands * time)} {found['who']}-{unit}s, and {_say(hands * time)} ÷ {_say(now)} = {_say(hands * time / now)}, if they all work at the same pace."


# --- shares, parts and what came before ------------------------------------------------------

_RATIO = re.compile(r"\b(?:ratio|proportions?)(?: of)? (\d+(?:\s?(?::|to)\s?\d+)+)|\b(\d+(?::\d+)+) ratio", re.I)
_BEFORE = re.compile(r"(\d+(?:\.\d+)?)\s?(?:%|percent|per cent) (?P<what>tip|service|tax|vat|gst|sales tax|off|discount|increase|rise|raise)\b", re.I)
_PART_OF = (
    re.compile(rf"\bwhat (?:%|percent|percentage|per cent) (?:of|is) {_N} (?P<how>is|of) {_N}"),
    re.compile(rf"\b{_N} (?:is|as) (?:what|a|an) (?:%|percent|percentage|per cent) of {_N}"),
    re.compile(rf"\b{_N} (?:out of|of|/) {_N} (?:as|is|in) (?:a |an |what )?(?:%|percent|percentage|per cent)"),
)
_PAID = re.compile(rf"{_N} (?:\w+ )?(?:an|per|/|a) ?(?:hour|hr)\b.*?{_N}(?:[ -]?(?:hours?|hrs?))(?: (?:a|per|each|every) (?P<per>day|week))?|{_N}(?:[ -]?(?:hours?|hrs?))(?: (?:a|per|each|every) (?P<per2>day|week))?.*?\b(?:at|for|on) {_N} (?:\w+ )?(?:an|per|a) (?:hour|hr)\b", re.I)


def _in_ratio(low: str) -> str | None:
    """"split 250 in the ratio 2:2:1": a part for each number."""
    found = _RATIO.search(low)
    whole = re.search(_N, _RATIO.sub("", re.sub(r"\b(?:between|among) \d+", "", low))) if found else None
    if not whole:
        return None
    parts = [int(n) for n in re.findall(r"\d+", found[1] or found[2])]
    total = _num(whole[1])
    if not sum(parts):
        return None
    one = total / sum(parts)
    shares = [_money(low, p * one) for p in parts]
    return f"**{join_items(shares)}**. {' + '.join(map(str, parts))} = {sum(parts)} parts, and {_say(total)} ÷ {sum(parts)} = {_say(one)} for one part."


def _before(low: str) -> str | None:
    """What it was before the tax, the tip or the sale: the sum is a division, never the percentage taken off again."""
    found = _BEFORE.search(low)
    asked = re.search(r"\b(?:before|without|excluding|ex|original(?:ly)?|pre[- ]?(?:tax|tip|vat|sale)|full price|first cost|was it)\b", low)
    price = re.findall(_N, low[:found.start()] + " " + low[found.end():]) if found and asked else []
    if len(price) != 1:
        return None
    rate, paid = _num(found[1]), _num(price[0])
    down = found["what"] in ("off", "discount")
    share = 1 - rate / 100 if down else 1 + rate / 100
    if share <= 0:
        return None
    return f"**{_money(low, round(paid / share, 2))}**. {_say(paid)} is {_say(share * 100)}% of it, so {_say(paid)} ÷ {_say(share)} = {_say(round(paid / share, 2))}."


def _part_of(low: str) -> str | None:
    """"what percent of 60 is 45", "45 out of 60 as a percentage"."""
    for at, pattern in enumerate(_PART_OF):
        if found := pattern.search(low):
            first, second = _num(found[1]), _num(found.groups()[-1])
            part, whole = (second, first) if at == 0 and found["how"] == "is" else (first, second)
            return f"**{_say(round(part / whole * 100, 2))}%**. {_say(part)} ÷ {_say(whole)} = {_say(round(part / whole, 4))}, times 100." if whole else None
    return None


def _paid(low: str) -> str | None:
    """Pay by the hour, over the week, the month and the year."""
    found = _PAID.search(low)
    if not found or re.search(r"%|\btax\b", low):
        return None
    rate, hours = (_num(found[1]), _num(found[2])) if found[1] else (_num(found[6]), _num(found[4]))
    per = found["per"] or found["per2"]
    if not per:
        return f"**{_money(low, rate * hours)}**. {_say(hours)} × {_say(rate)}."
    week = rate * hours * (5 if per == "day" else 1)
    year = _money(low, week * 52)
    lead = f"**{year} a year**" if re.search(r"\b(?:year|yearly|annual\w*|salary)\b", low) else f"**{_money(low, week)} a week**, {year} a year"
    return (f"{lead}, before tax. That is {_say(hours)} × {_say(rate)} = {_money(low, rate * hours)} a {per}{', 5 days a week' if per == 'day' else ''}, times 52 weeks, or about {_money(low, round(week * 52 / 12, 2))} a month. "
            "Unpaid weeks off would come out of it.")


#: These read their own shape whole, so they need no asking word beside them ("yearly pay?").
_CERTAIN = (_in_ratio, _split_bill, _part_left, _before, _part_of, _paid, _flour)
_KINDS = (_ends_at, _saved_up, _by_what_percent, _at_that_rate, _saved, _worked_by, _tipped, _rounded, _priced, _moved, _clocked, _scaled, _shared, _times, _kept)


def answer(request: Request) -> str | None:
    low = _figures(request.low)
    if not re.search(r"\d", low) or request.given and not re.search(r"\bratio\b", low):
        return None
    if (made := next((made for kind in _CERTAIN if (made := kind(low))), None)) and not re.search(r"\b(?:remind|notes?)\b", low):
        return made
    if request.given or not (_ASKS.search(low) or _TIPPED.search(low)) or re.search(r"\b(?:remind|notes?|save(?! \W?\d)|log)\b", low):
        return None
    return next((made for kind in _KINDS if (made := kind(low))), None)
