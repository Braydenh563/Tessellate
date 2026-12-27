"""Units, oven marks, spoons and cups, and a recipe for more or fewer: from the app's own unit table and oven card."""

from __future__ import annotations

import datetime
import functools
import re
from fractions import Fraction

from tessellate.ai import composer_known, realise, utilities
from tessellate.ai.composer_figures_words import N, figures, mixed, only, say

# --- gas marks -------------------------------------------------------------------------


@functools.lru_cache(maxsize=1)
def _oven() -> dict[int, tuple[int, int]]:
    """gas mark -> (°C, °F), read from the written card on oven temperatures."""
    rows = (re.findall(r"(\d+)C = (\d+)F = gas (\d+)", card["answer"]) for card in composer_known.cards("advice"))
    return {int(g): (int(c), int(f)) for found in rows for c, f, g in found}


_MARK = re.compile(r"\bgas(?: mark)? (\d+)\b")
_HEAT = re.compile(rf"\b{N} ?(?:°|degrees? )?(c|f|celsius|fahrenheit|centigrade)\b")


def _gas(low: str) -> str | None:
    if "gas" not in low:
        return None
    mark = _MARK.search(low)
    if mark:
        if not only(low, float(mark[1])) or int(mark[1]) not in _oven():
            return None
        c, f = _oven()[int(mark[1])]
        lead, other = (f"{f} °F", f"{c} °C") if re.search(r"\b(?:to|in|into) (?:°?f\b|fahrenheit)", low) else (f"{c} °C", f"{f} °F")
        return f"**{lead}** ({other}). That is gas mark {mark[1]}; a fan oven wants about 20 °C lower."
    heat = _HEAT.search(low)
    if not heat or not only(low, float(heat[1])):
        return None
    at = 1 if heat[2].startswith("f") else 0
    gas, pair = min(_oven().items(), key=lambda row: abs(row[1][at] - float(heat[1])))
    if abs(pair[at] - float(heat[1])) > (13 if at else 6):
        return None
    return f"**About gas mark {gas}**. Gas mark {gas} is {pair[0]} °C, or {pair[1]} °F."


# --- units -----------------------------------------------------------------------------

_NAMES = "|".join(sorted((re.escape(n) for n in utilities.UNITS), key=len, reverse=True))
_FILLER = re.compile(r"^(?:(?:so|ok|okay|hey|and|then|also|can you|could you|tell me|convert|change|what(?:'s| is| are)?|whats|how much is|how (?:tall|long|heavy|far|big) is|i(?:'m| am)?|i weigh|i'm) )+")
_TO = re.compile(rf"^{N} ?({_NAMES}) (?:to|into|in|as|is how many|equals how many|is what in) (?:a |an )?(.+)$")
_HOW_MANY = re.compile(rf"^how many ({_NAMES}) (?:are |is |make |makes )?(?:there )?(?:in|is|are|make|makes|equals?) (?:a |an )?(?:{N} ?)?({_NAMES})$")
_PAIR = re.compile(rf"^{N} ?({_NAMES})(?: and)? {N} ?({_NAMES})? (?:to|into|in|as) (.+)$")
_SPLIT_INTO = {("stone", "pounds"): ("st", "lb", 14), ("feet", "inches"): ("ft", "in", 12)}

def _converted(value: float, a: tuple, b: tuple) -> float:
    return utilities._temperature(value, a[2], b[2]) if a[0] == "temperature" else value * a[1] / b[1]


#: "my waist is 27 inches, what is that in cm": the figure first, then what it is wanted in.
_THAT_IN = re.compile(rf"\b{N} ?({_NAMES})\b[^0-9]*?[,.;?!]? (?:so |and )?(?:what(?:'s| is|s)|how (?:much|long|tall|heavy|far|big|hot) is) (?:that|it|this) (?:in|to|into) (?:a |an )?(.+)$")


def _units(low: str) -> str | None:
    if (found := _THAT_IN.search(low)) and only(low, float(found[1])):
        return _one_way(float(found[1]), found[2], found[3])
    asked = re.sub(r"\b(?:degrees? )(?=[cf]\b)|°(?=[cf]\b)", "", _FILLER.sub("", low)).replace(" deg ", " ")
    asked = re.sub(r"^(\d+(?:\.\d+)?) ?(?:foot|ft|feet|') ?(\d+(?:\.\d+)?) ?(?:inches|inch|in\b|\")?(?= (?:to|into|in|as) )", r"\1 ft \2 in", asked)
    if found := _HOW_MANY.match(asked):
        return _one_way(float(found[2] or 1), found[3], found[1])
    if found := _TO.match(asked):
        return _one_way(float(found[1]), found[2], found[3])
    if (found := _PAIR.match(asked)) and found[4]:
        a, c, b = utilities.UNITS[found[2]], utilities.UNITS[found[4]], utilities.UNITS.get(found[5])
        if not b or not a[0] == c[0] == b[0] or a[0] == "temperature":
            return None
        metric = float(found[1]) * a[1] + float(found[3]) * c[1]
        result = metric / b[1]
        return f"**{say(result)} {utilities._one(result, b[2])}**. {found[1]} {found[2]} {found[3]} {found[4]} added together, then converted."
    return None


def _one_way(value: float, source: str, target: str) -> str | None:
    a = utilities.UNITS.get(source)
    if compound := re.match(rf"^({_NAMES}) (?:and|&) ({_NAMES})$", target):
        return _two_parts(value, a, utilities.UNITS[compound[1]], utilities.UNITS[compound[2]])
    b = utilities.UNITS.get(target)
    if b and b[2] == "stone" and a and a[0] == "mass" and a[2] not in ("stone", "pounds"):
        return _two_parts(value, a, b, utilities.UNITS["lb"])
    if not a or not b or a[0] != b[0] or "tons" in (a[2], b[2]) or a == b:
        return None
    result = _converted(value, a, b)
    given, got = f"{say(value)} {utilities._one(value, a[2])}", f"{utilities._said(result)} {utilities._one(result, b[2])}"
    return f"**{got}**. {_working(value, a, b, given)}"


def _working(value: float, a: tuple, b: tuple, given: str) -> str:
    if a[0] == "temperature":
        steps = {("°F", "°C"): f"({say(value)} − 32) × 5 ÷ 9", ("°C", "°F"): f"{say(value)} × 9 ÷ 5 + 32", ("°C", "K"): f"{say(value)} + 273.15", ("K", "°C"): f"{say(value)} − 273.15"}
        return f"{steps.get((a[2], b[2]), given)}."
    factor = a[1] / b[1]
    said = f"1 {utilities._one(1, a[2])} is {factor:,.6g} {utilities._one(factor, b[2])}" if factor >= 1 else f"1 {utilities._one(1, b[2])} is {1 / factor:,.6g} {utilities._one(1 / factor, a[2])}"
    if a[0] == "data" and (a[1] >= 1000 or b[1] >= 1000) and "bytes" in a[2] + b[2] and factor not in (1, 8):
        said += " (some systems count 1,024)"
    return f"{said}."


def _two_parts(value: float, a: tuple | None, big: tuple, small: tuple) -> str | None:
    """"70 kg in stone and pounds": whole stones, then what is left."""
    split = _SPLIT_INTO.get((big[2], small[2]))
    if not split or not a or a[0] != big[0]:
        return None
    short_big, short_small, per = split
    total = round(value * a[1] / small[1], 1)
    whole, rest = divmod(total, per)
    given = f"{say(value)} {utilities._one(value, a[2])}"
    return f"**{say(whole)} {short_big} {say(round(rest, 1))} {short_small}**. {given} is {total:,.1f} {small[2]}, and {per} make one {utilities._one(1, big[2])}."


# --- a recipe for more or fewer --------------------------------------------------------

_AMOUNT = r"(?:(\d+) )?(\d+)/(\d+)|(\d+(?:\.\d+)?)"
_KITCHEN_UNITS = r"cups?|tbsp|tsp|tablespoons?|teaspoons?|g|grams?|kg|ml|l|litres?|oz|ounces?|lbs?|pounds?|cloves?|tins?|cans?|packs?|pinch(?:es)?|slices?|sticks?"
_ITEM = re.compile(rf"^(?:(?:and|of|plus|with) )*(?:{_AMOUNT}) ?(?P<unit>(?:{_KITCHEN_UNITS})\b)?(?: of)?(?P<name>(?: (?!a\b|an\b|for\b|to\b|in\b|how\b|what\b)[a-z-]+){{0,3}})$")
_BY_WORD = {"halve": Fraction(1, 2), "half": Fraction(1, 2), "halving": Fraction(1, 2), "double": Fraction(2), "doubling": Fraction(2), "triple": Fraction(3), "treble": Fraction(3)}
_TIMES_SAID = re.compile(r"^(?:(?:how do i|can you|i want to|i need to|if i|what is|whats) )?(halve|half|halving|double|doubling|triple|treble)(?: (?:a|the|this|my))?(?: recipe(?: (?:with|of|for|(?:that |which )?(?:has|uses|needs|takes|calls for)))?)?:? (.+?)(?:[?.,;]? (?:what|how much|how many)\b[^0-9]*)?$")
_SERVES = (
    re.compile(r"\b(?:for|serves|feeds|makes) (?P<new>\d+)(?: people)? (?:instead of|rather than|not) (?P<old>\d+)(?: people)?\b:?"),
    re.compile(r"\b(?:recipe )?(?:for|serves|feeds) (?P<old>\d+)(?: people)? (?:needs?|uses?|has|takes?|calls? for) (?P<items>.+?),? (?:how much (?:is that |do i need |would i need )?|what about |i need it |scale (?:it )?)?(?:for|to (?:serve|feed)) (?P<new>\d+)(?: people)?$"),
)
_PLURAL = ("cup", "clove", "tin", "can", "pack", "slice", "stick")


def _recipe(low: str) -> str | None:
    """"halve 1 1/3 cups flour and 3 eggs", "for 6 instead of 4: ..."."""
    if found := _TIMES_SAID.match(low):
        return _scaled(found[2], _BY_WORD[found[1]], f"each amount × {mixed(_BY_WORD[found[1]])}")
    for pattern in _SERVES:
        if not (found := pattern.search(low)):
            continue
        if (one := found.groupdict().get("items")) and not re.search(r",| and |/", one):
            return None  # one thing for more people is a story sum, worked there
        items = found.groupdict().get("items") or low[found.end():].strip(" :,") or low[:found.start()].strip(" :,")
        old, new = int(found["old"]), int(found["new"])
        if not old or not new:
            return None
        rest = low.replace(items, " ", 1)
        if not only(rest, old, new):
            return None
        return _scaled(re.sub(r"^.*?:\s*", "", items), Fraction(new, old), f"each amount × {new}/{old}")
    return None


def scaled(items: str, by: Fraction, keep: bool = False) -> list[str] | None:
    """Each "amount unit name" of a list times `by`. A piece with no amount ("salt") fails the list, or with
    `keep` stays as written."""
    made = []
    for piece in re.split(r",\s*|\s+and\s+(?=\d)|\s+plus\s+(?=\d)", items.strip(" :,")):
        item = _ITEM.match(piece.strip().lower() if keep else piece.strip())
        if not item or not (item["unit"] or item["name"].strip()):
            if not keep:
                return None
            made.append(piece.strip())
            continue
        made.append(_scaled_item(item, by))
    return made or None


def _scaled_item(item: re.Match, by: Fraction) -> str:
    whole, top, under, plain = item.groups()[:4]
    amount = (Fraction(plain) if plain else Fraction(int(whole or 0)) + Fraction(int(top), int(under))) * by
    unit = item["unit"] or ""
    if unit.rstrip("s") in _PLURAL:
        unit = unit.rstrip("s") + ("s" if amount > 1 else "")
    name = re.sub(r"^ (?:of )?", "", item["name"]).strip()
    shown = say(float(amount)) if unit in ("g", "kg", "ml", "l", "grams", "gram") else mixed(amount)
    return " ".join(p for p in (shown, unit, name) if p)


def _scaled(items: str, by: Fraction, how: str) -> str | None:
    made = scaled(items, by)
    return f"**{realise.join_items(made)}**. That is {how}." if made else None


def answer(low: str, _today: datetime.date) -> str | None:
    if not figures(low):
        return None
    return _gas(low) or _units(low) or _recipe(low)
