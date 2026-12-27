"""The unit and currency tables `recognise` reads and `ai/utilities.py` converts with (audit K24, BK11).

Moved whole out of `ai/recognise.py`: the tables have no dependency on the
reader, which imports them. No network and no app imports (decision 56);
currency rates stay in `utilities` with their date.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from tessellate.core.lazyre import lazy_compile


# --- units and currencies (the tables `ai/utilities.py` converts with) -------------

#: name -> (dimension, size in the dimension's base unit, the name said).
#: Base units: metre, kilogram, litre, second, square metre, metre per second,
#: byte, joule, watt, pascal, degree of arc, hertz, newton, volt, ampere, ohm,
#: ampere hour, percent, bit per second, lumen, lux. Temperature converts by
#: formula, not by size. Single letters and words that are also words ("in",
#: "st") are read only glued to a number ("5in", "10k"): see `GLUED_ONLY`.
UNITS: dict[str, tuple[str, float, str]] = {}


def _unit(dimension: str, size: float, said: str, *names: str) -> None:
    for name in (said, *names):
        UNITS[name] = (dimension, size, said)


for _args in (
    ("length", 1e-9, "nanometres", "nm", "nanometre", "nanometer", "nanometers"),
    ("length", 1e-6, "micrometres", "µm", "um", "micron", "microns", "micrometre", "micrometer", "micrometers"),
    ("length", 0.001, "millimetres", "mm", "millimetre", "millimeter", "millimeters"),
    ("length", 0.01, "centimetres", "cm", "centimetre", "centimeter", "centimeters"),
    ("length", 0.1, "decimetres", "dm", "decimetre", "decimeter", "decimeters"),
    ("length", 1.0, "metres", "m", "metre", "meter", "meters"),
    ("length", 1000.0, "kilometres", "km", "kms", "kilometre", "kilometer", "kilometers", "k"),
    ("length", 0.0254, "inches", "in", "inch", '"'),
    ("length", 0.1016, "hands", "hand"),
    ("length", 0.3048, "feet", "ft", "foot"),
    ("length", 0.9144, "yards", "yd", "yds", "yard"),
    ("length", 1.8288, "fathoms", "fathom"),
    ("length", 20.1168, "chains", "chain"),
    ("length", 201.168, "furlongs", "furlong"),
    ("length", 1609.344, "miles", "mi", "mile"),
    ("length", 1852.0, "nautical miles", "nmi", "nautical mile"),
    ("length", 4828.032, "leagues", "league"),
    ("length", 1.495978707e11, "astronomical units", "au", "astronomical unit"),
    ("length", 9.4607304725808e15, "light years", "ly", "light year", "light-year", "light-years"),
    ("mass", 1e-9, "micrograms", "µg", "mcg", "ug", "microgram"),
    ("mass", 0.000001, "milligrams", "mg", "milligram"),
    ("mass", 0.0002, "carats", "ct", "carat"),
    ("mass", 0.00006479891, "grains", "grain"),
    ("mass", 0.001, "grams", "g", "gram", "gr"),
    ("mass", 1.0, "kilograms", "kg", "kgs", "kilogram", "kilo", "kilos"),
    ("mass", 1000.0, "tonnes", "t", "tonne", "metric ton", "metric tons"),
    #: "ton" alone is three weights: `utilities._convert` asks which (T2).
    ("mass", 1000.0, "tons", "ton"),
    ("mass", 907.18474, "short tons", "short ton", "us ton", "us tons"),
    ("mass", 1016.0469088, "long tons", "long ton", "uk ton", "uk tons"),
    ("mass", 50.80234544, "hundredweight", "cwt"),
    ("mass", 0.028349523125, "ounces", "oz", "ounce"),
    ("mass", 0.0311034768, "troy ounces", "ozt", "troy ounce"),
    ("mass", 0.00155517384, "pennyweights", "dwt", "pennyweight"),
    ("mass", 0.45359237, "pounds", "lb", "lbs", "pound"),
    ("mass", 6.35029318, "stone", "st", "stones"),
    ("volume", 0.001, "millilitres", "ml", "millilitre", "milliliter", "milliliters"),
    ("volume", 0.01, "centilitres", "cl", "centilitre", "centiliter", "centiliters"),
    ("volume", 0.1, "decilitres", "dl", "decilitre", "deciliter", "deciliters"),
    ("volume", 1.0, "litres", "l", "litre", "liter", "liters", "ltr"),
    ("volume", 100.0, "hectolitres", "hl", "hectolitre", "hectoliter", "hectoliters"),
    ("volume", 1000.0, "cubic metres", "m3", "m³", "cu m", "cubic metre", "cubic meter", "cubic meters"),
    ("volume", 0.001, "cubic centimetres", "cc", "cm3", "cm³", "cubic centimetre", "cubic centimeter", "cubic centimeters"),
    ("volume", 0.016387064, "cubic inches", "in3", "cu in", "cubic inch"),
    ("volume", 28.316846592, "cubic feet", "ft3", "cu ft", "cubic foot"),
    ("volume", 0.00492892159375, "teaspoons", "tsp", "teaspoon"),
    ("volume", 0.01, "dessertspoons", "dsp", "dessertspoon"),
    ("volume", 0.01478676478125, "tablespoons", "tbsp", "tablespoon"),
    ("volume", 0.2365882365, "cups", "cup"),
    ("volume", 0.0295735295625, "fluid ounces", "fl oz", "floz", "fluid ounce"),
    ("volume", 0.0284130625, "UK fluid ounces", "uk fl oz", "uk fluid ounce", "uk fluid ounces"),
    ("volume", 0.1420653125, "gills", "gill"),
    ("volume", 0.473176473, "US pints", "pint", "pints", "us pint", "us pints"),
    ("volume", 0.56826125, "UK pints", "uk pint", "uk pints", "imperial pint", "imperial pints"),
    ("volume", 0.946352946, "US quarts", "quart", "quarts", "qt", "us quart", "us quarts"),
    ("volume", 1.1365225, "UK quarts", "uk quart", "uk quarts", "imperial quart", "imperial quarts"),
    ("volume", 3.785411784, "US gallons", "gallon", "gallons", "gal", "us gallon", "us gallons"),
    ("volume", 4.54609, "UK gallons", "uk gallon", "uk gallons", "imperial gallon", "imperial gallons"),
    ("volume", 158.987294928, "barrels", "bbl", "barrel"),
    ("time", 1e-9, "nanoseconds", "ns", "nanosecond"),
    ("time", 1e-6, "microseconds", "µs", "microsecond"),
    ("time", 0.001, "milliseconds", "ms", "millisecond"),
    ("time", 1.0, "seconds", "s", "sec", "secs", "second"),
    ("time", 60.0, "minutes", "min", "mins", "minute"),
    ("time", 3600.0, "hours", "h", "hr", "hrs", "hour"),
    ("time", 86400.0, "days", "day"),
    ("time", 604800.0, "weeks", "week", "wk", "wks"),
    ("time", 1209600.0, "fortnights", "fortnight"),
    ("time", 2629800.0, "months", "month", "mo"),
    ("time", 31557600.0, "years", "year", "yr", "yrs"),
    ("time", 315576000.0, "decades", "decade"),
    ("time", 3155760000.0, "centuries", "century"),
    ("time", 31557600000.0, "millennia", "millennium"),
    ("area", 0.000001, "square millimetres", "mm2", "mm²", "sq mm", "square millimetre"),
    ("area", 0.0001, "square centimetres", "cm2", "cm²", "sq cm", "square centimetre"),
    ("area", 1.0, "square metres", "m2", "m²", "sq m", "square metre", "square meters", "square meter"),
    ("area", 1000000.0, "square kilometres", "km2", "km²", "sq km", "square kilometre"),
    ("area", 0.00064516, "square inches", "in2", "sq in", "square inch"),
    ("area", 0.09290304, "square feet", "ft2", "sq ft", "square foot"),
    ("area", 0.83612736, "square yards", "yd2", "sq yd", "square yard"),
    ("area", 2589988.110336, "square miles", "mi2", "sq mi", "square mile"),
    ("area", 10000.0, "hectares", "ha", "hectare"),
    ("area", 4046.8564224, "acres", "acre", "ac"),
    ("speed", 1 / 3.6, "kilometres an hour", "km/h", "kph", "kmh", "kilometres per hour", "kilometers per hour"),
    ("speed", 0.44704, "miles an hour", "mph", "miles per hour"),
    ("speed", 1.0, "metres a second", "m/s", "metres per second", "meters per second"),
    ("speed", 0.3048, "feet a second", "ft/s", "fps", "feet per second"),
    ("speed", 0.514444, "knots", "kn", "knot", "kt"),
    ("data", 0.125, "bits", "bit"),
    ("data", 125.0, "kilobits", "kbit", "kilobit"),
    ("data", 125000.0, "megabits", "mbit", "megabit"),
    ("data", 1.25e8, "gigabits", "gbit", "gigabit"),
    ("data", 1.0, "bytes", "b", "byte"),
    ("data", 1e3, "kilobytes", "kb", "kilobyte"),
    ("data", 1e6, "megabytes", "mb", "megabyte"),
    ("data", 1e9, "gigabytes", "gb", "gigabyte"),
    ("data", 1e12, "terabytes", "tb", "terabyte"),
    ("data", 1e15, "petabytes", "pb", "petabyte"),
    ("data", 1024.0, "kibibytes", "kib", "kibibyte"),
    ("data", 1048576.0, "mebibytes", "mib", "mebibyte"),
    ("data", 1073741824.0, "gibibytes", "gib", "gibibyte"),
    ("data", 1099511627776.0, "tebibytes", "tib", "tebibyte"),
    ("data rate", 1e3, "kilobits a second", "kbps", "kb/s", "kilobits per second"),
    ("data rate", 1e6, "megabits a second", "mbps", "mbit/s", "megabits per second"),
    ("data rate", 1e9, "gigabits a second", "gbps", "gbit/s", "gigabits per second"),
    ("energy", 1.0, "joules", "j", "joule"),
    ("energy", 1000.0, "kilojoules", "kj", "kilojoule"),
    ("energy", 1e6, "megajoules", "mj", "megajoule"),
    ("energy", 4184.0, "kilocalories", "kcal", "calories", "calorie", "cal", "kilocalorie"),
    ("energy", 3600.0, "watt hours", "wh", "watt hour", "watt-hour", "watt-hours"),
    ("energy", 3.6e6, "kilowatt hours", "kwh", "kilowatt hour", "kilowatt-hour", "kilowatt-hours"),
    ("energy", 3.6e9, "megawatt hours", "mwh", "megawatt hour"),
    ("energy", 1055.05585262, "British thermal units", "btu", "btus", "british thermal unit"),
    ("energy", 105505585.262, "therms", "therm"),
    ("energy", 1.602176634e-19, "electronvolts", "ev", "electronvolt", "electron volts"),
    ("power", 1.0, "watts", "w", "watt"),
    ("power", 1e3, "kilowatts", "kw", "kilowatt"),
    ("power", 1e6, "megawatts", "mw", "megawatt"),
    ("power", 1e9, "gigawatts", "gw", "gigawatt"),
    ("power", 745.69987158227022, "horsepower", "hp", "bhp"),
    ("pressure", 1.0, "pascals", "pa", "pascal"),
    ("pressure", 100.0, "hectopascals", "hpa", "hectopascal"),
    ("pressure", 1000.0, "kilopascals", "kpa", "kilopascal"),
    ("pressure", 1e6, "megapascals", "mpa", "megapascal"),
    ("pressure", 1e5, "bar", "bars"),
    ("pressure", 100.0, "millibars", "mbar", "millibar"),
    ("pressure", 6894.757293168, "pounds per square inch", "psi"),
    ("pressure", 101325.0, "atmospheres", "atm", "atmosphere"),
    ("pressure", 133.322387415, "millimetres of mercury", "mmhg"),
    ("pressure", 3386.389, "inches of mercury", "inhg"),
    ("pressure", 133.32236842, "torr",),
    ("angle", 1.0, "degrees", "deg", "degree"),
    ("angle", 57.29577951308232, "radians", "rad", "radian"),
    ("angle", 0.9, "gradians", "grad", "gradian", "gon"),
    ("angle", 360.0, "turns", "turn", "revolutions", "revolution"),
    ("angle", 1 / 60, "arcminutes", "arcmin", "arcminute"),
    ("angle", 1 / 3600, "arcseconds", "arcsec", "arcsecond"),
    ("frequency", 1.0, "hertz", "hz"),
    ("frequency", 1e3, "kilohertz", "khz"),
    ("frequency", 1e6, "megahertz", "mhz"),
    ("frequency", 1e9, "gigahertz", "ghz"),
    ("frequency", 1 / 60, "revolutions a minute", "rpm", "revolutions per minute"),
    ("frequency", 1 / 60, "beats a minute", "bpm", "beats per minute"),
    ("force", 1.0, "newtons", "newton"),
    ("force", 4.4482216152605, "pounds force", "lbf", "pound force", "pound-force"),
    ("force", 9.80665, "kilograms force", "kgf", "kilogram force", "kilogram-force"),
    ("voltage", 1.0, "volts", "v", "volt"),
    ("voltage", 0.001, "millivolts", "mv", "millivolt"),
    ("voltage", 1000.0, "kilovolts", "kv", "kilovolt"),
    ("current", 1.0, "amps", "amp", "ampere", "amperes"),
    ("current", 0.001, "milliamps", "ma", "milliamp", "milliampere", "milliamperes"),
    ("resistance", 1.0, "ohms", "ohm", "Ω"),
    ("resistance", 1000.0, "kilohms", "kohm", "kΩ", "kilohm"),
    ("charge", 1.0, "amp hours", "ah", "amp hour", "amp-hour", "amp-hours"),
    ("charge", 0.001, "milliamp hours", "mah", "milliamp hour", "milliamp-hours"),
    ("ratio", 1.0, "percent", "%", "per cent", "pc"),
    ("ratio", 0.1, "per mille", "‰", "permille"),
    ("ratio", 0.0001, "parts per million", "ppm"),
    ("luminous flux", 1.0, "lumens", "lm", "lumen"),
    ("illuminance", 1.0, "lux", "lx"),
    ("temperature", 1.0, "°C", "c", "celsius", "°c", "degrees c", "degrees celsius", "centigrade"),
    ("temperature", 1.0, "°F", "f", "fahrenheit", "°f", "degrees f", "degrees fahrenheit"),
    ("temperature", 1.0, "K", "kelvin"),
):
    _unit(*_args)

#: Names read only when glued to their number: "10k" is ten kilometres, "10 k"
#: is nothing; "5in" is five inches, "5 in the morning" is not.
GLUED_ONLY = frozenset(n for n in UNITS if len(n) == 1) | {"in", "st", "ac", "kn", "kt", "gr", "pc", "mo", "ma", "ah", "lm", "ct", "rad", "turn", "turns", "grad", "gon"}
#: Names the converter reads that a sentence does not: "1990s" is a decade,
#: not 1,990 seconds.
NOT_IN_TEXT = frozenset({"s", '"'})
#: Symbols a person writes spaced and in capitals: "a 60 W bulb", "12 V".
SPACED_CAPITALS = frozenset({"W", "V", "J", "K"})

#: Currency names to ISO codes. Rates are not here: `utilities.RATES` holds
#: them with the date they were set (decision 43).
CURRENCY_NAMES = {
    "usd": "USD", "dollar": "USD", "dollars": "USD", "us dollars": "USD", "bucks": "USD", "$": "USD",
    "eur": "EUR", "euro": "EUR", "euros": "EUR", "€": "EUR",
    "gbp": "GBP", "pound": "GBP", "pounds": "GBP", "pounds sterling": "GBP", "quid": "GBP", "£": "GBP",
    "jpy": "JPY", "yen": "JPY", "¥": "JPY", "aud": "AUD", "australian dollars": "AUD", "cad": "CAD", "canadian dollars": "CAD",
    "nzd": "NZD", "new zealand dollars": "NZD", "chf": "CHF", "swiss francs": "CHF", "francs": "CHF", "cny": "CNY", "yuan": "CNY",
    "rmb": "CNY", "inr": "INR", "rupees": "INR", "sek": "SEK", "kronor": "SEK", "nok": "NOK", "dkk": "DKK", "sgd": "SGD",
    "hkd": "HKD", "mxn": "MXN", "pesos": "MXN", "brl": "BRL", "reais": "BRL", "zar": "ZAR", "rand": "ZAR", "krw": "KRW",
    "won": "KRW", "pln": "PLN", "zloty": "PLN",
}


# --- counted things ("5 sets", "3 loaves of bread"): the `count` kind of `recognise` ---------------

#: Number words a count may start with (the fact layer's reading, "a dozen of ...").
COUNT_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "a dozen": 12, "half a dozen": 6,
}
#: A number with one of these is a duration, read as such, never counted.
_COUNT_TIME = frozenset(
    "second seconds secs sec minute minutes mins min hour hours hrs hr day days week weeks month months year years".split()
)
#: Words counted that no unit table holds.
COUNTED_UNITS = frozenset(
    "sets reps laps times steps pages words people notes loaves cups tbsp tsp grit items tickets users testers".split()
)


def counted_noun(word: str) -> bool:
    """Whether the word after a number names things counted: a known one, or a plural of more than three letters."""
    if word not in COUNTED_UNITS and not (word.endswith("s") and len(word) > 3 and word not in ("is", "was", "this", "has", "as", "less")):
        return False
    return word not in ("am", "pm", "st", "nd", "rd", "th") and word not in _COUNT_TIME


def below_zero(kind: str, value: float) -> str:
    """The one-line note for a negative size: a length, mass, area or volume has none (a temperature does), so the
    number is converted as typed and said so, not refused (L-general-436)."""
    if value >= 0 or kind not in ("length", "mass", "area", "volume"):
        return ""
    return f"\nNote: A {kind} is never below zero, so this converts the number as typed."


#: "the 24 hour clock" names a way of telling time, not a quantity of hours.
_CLOCK_STYLE = re.compile(r"\b(?:12|24)[ -]?(?:hour|hr|h)s?(?=[ -]?(?:clock|time|format|notation)\b)", re.IGNORECASE)


def without_clock_style(text: str) -> str:
    """`text` with each "24 hour clock" phrase blanked, so its 24 is not read as a figure."""
    return _CLOCK_STYLE.sub(" ", text)


#: "27:40", "1:05:30": a stopwatch time. Not a clock ("at 7:30", "7:30am"),
#: and not a pace or a rate ("5:38/km", "5:38 per km", "5:38 min/km").
_STOPWATCH = re.compile(r"(?<![\d:])(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)(?![\d:])(?!\s*(?:am|pm|a\.m|p\.m|/|per\b|min\s*/|mins?\s+per\b))", re.IGNORECASE)
_AT_CLOCK = re.compile(r"\b(?:at|by|from|until|till|around|before|after)\s*$", re.IGNORECASE)


def stopwatch_times(text: str) -> list[tuple[int, int, int]]:
    """(seconds, start, end) for each stopwatch time in `text` (L-chat-629's
    runs: "Ran 5km in 27:40"), read here so no other file reads a time."""
    out = []
    for found in _STOPWATCH.finditer(text or ""):
        if _AT_CLOCK.search(text[max(0, found.start() - 12):found.start()]):
            continue
        hours, minutes, seconds = int(found.group(1) or 0), int(found.group(2)), int(found.group(3))
        if found.group(1) and minutes > 59:
            continue
        out.append((hours * 3600 + minutes * 60 + seconds, found.start(), found.end()))
    return out


#: How far or how long a run was: under a note's name for it, a run done ("Running: 5k in 27:40").
_HOW_FAR = lazy_compile(r"\b\d+(?:\.\d+)? ?(?:k|km|kms|mi|miles?|laps?|lengths?|min|mins|minutes?|hours?)\b|\b\d{1,2}:\d\d\b", re.I)
#: "Bake at 220 for 25 minutes": an oven's figure with no degree sign, never a weight or a time.
_OVEN_AT = lazy_compile(r"\b(?:bak\w+|roast\w*|cook\w*|oven|preheat\w*|grill\w*)\b[^.;\n]{0,24}?\b(?:at|to|on)\s+([1-4]\d0)\b(?!\s?(?:g|ml|kg|grams?|minutes?|mins?)\b)", re.I)


def says_how_far(text: str) -> bool:
    """Whether a line gives a distance, a length of time or a stopwatch time."""
    return bool(_HOW_FAR.search(text))


def oven_figure(text: str) -> str:
    """The heat an oven is set to where no degree sign is written; "" for none."""
    return found[1] if (found := _OVEN_AT.search(text)) else ""


#: A bill is an amount said as money beside "due"; a recipe is two or more kitchen measures (filing_first reads both through here).
_BILL = lazy_compile(r"\b(?:over)?due\b[^.\n]{0,60}?(?:[$£€]\s?\d|\b\d+(?:\.\d{2})?\s?(?:dollars|bucks|pounds|euros)\b)", re.I)
_KITCHEN = lazy_compile(r"\b\d+(?:[./]\d+)?\s?(?:cups?|tbsp|tsp|tablespoons?|teaspoons?|g|kg|ml|grams?|cloves?|eggs?)\b|\bpinch of\b", re.I)


def says_bill(text: str) -> bool:
    """Whether `text` puts an amount of money beside "due" or "overdue"."""
    return bool(_BILL.search(text or ""))


def kitchen_measures(text: str) -> int:
    """How many kitchen measures ("2 cups", "1 tsp", "pinch of") `text` holds."""
    return len(_KITCHEN.findall(text or ""))


#: The near windows a command of the same name lists, as said ("what did I write yesterday"): `slash_chain` builds
#: its clause shapes around these, so the reader stays here and the shape stays there.
NEAR_WINDOWS = {"today": "today", "yesterday": "yesterday", "thisweek": "this week"}

_STAY = lazy_compile(r"\bfor (?P<length>\d+ (?:nights?|days?|weeks?|months?|hours?|minutes?))\b", re.I)
_TIMED_DISTANCE = lazy_compile(r"\b(?P<far>\d+(?:\.\d+)?) ?(?P<unit>km|k|mi|miles?|m|laps?|lengths?) in (?P<t>\d+)(?::(?P<s>\d\d))? ?(?:minutes?|mins?)?\b", re.I)
#: A figure written without a currency sign: "Paid electricity 84.20", "Netflix 10.99", never one with a unit of its own.
_BARE_PRICE = lazy_compile(r"(?<![\w$£€¥.,:/-])(\d{1,3}(?:,\d{3})*|\d+)(\.\d{2})(?![\w.,:/%-]*\d)(?!\s?(?:st|nd|rd|th|am|pm|%|km|kg|mins?|hours?|days?|weeks?|months?|years?)\b)", re.I)


def stay_length(text: str) -> str:
    """How long something lasts, as written: "6 nights" of "staying for 6 nights"; "" when no length is said."""
    found = _STAY.search(text or "")
    return found["length"] if found else ""


def timed_distance(text: str) -> tuple[str, float, int] | None:
    """(kind, distance in the kind's base, seconds) of "5k in 25" or "20 laps in 18:30": metres for a length, else laps
    or pool lengths, whose size no note gives, so the two are never set against a distance."""
    found = _TIMED_DISTANCE.search(text or "")
    if not found:
        return None
    unit, far = found["unit"].lower(), float(found["far"])
    seconds = int(found["t"]) * 60 + int(found["s"] or 0)
    if unit.startswith(("lap", "length")):
        return unit.rstrip("s"), far, seconds
    return "m", far * UNITS[unit][1], seconds


def bare_prices(text: str) -> list[tuple[float, int, int]]:
    """(value, start, end) of each figure with two decimals and no sign ("84.20"); a whole number may be a count."""
    return [(float(m.group(1).replace(",", "") + m.group(2)), m.start(), m.end()) for m in _BARE_PRICE.finditer(text or "")]


#: Money said in words. "Pounds" is a weight as often, so it is money only where its clause pays, prices or owes something;
#: the other names are never anything else. A currency with no sign of its own ("85 rand") is left as it was.
_SIGN_OF = {"pound": "£", "pounds": "£", "quid": "£", "gbp": "£", "dollar": "$", "dollars": "$", "bucks": "$", "euro": "€", "euros": "€", "eur": "€"}
_WORDED = lazy_compile(rf"(?<![\w.,$£€¥-])(\d{{1,3}}(?:,\d{{3}})+(?:\.\d{{1,2}})?|\d{{1,9}}(?:\.\d{{1,2}})?)(k)? ?({'|'.join(sorted(_SIGN_OF, key=len, reverse=True))})\b", re.I)
_PAYS = lazy_compile(
    r"\b(?:pa(?:y|ys|id|ying)|charg\w+|cost\w*|spen[dt]\w*|pric\w+|quot\w+|ow(?:e|es|ed|ing)|rent|bills?|invoic\w+|budget\w*|fees?|fares?|deposits?|refund\w*|worth|earn\w*"
    r"|salary|wages?|b(?:uy|ought)|s(?:ell|old)|lent|lend|borrow\w*|sav(?:e|ed|ings)|tips?|donat\w+|money|cash|cheque|bank|tickets?|due|for (?:petrol|fuel|food))\b", re.I)
_WEIGHS = lazy_compile(r"\b(?:weigh\w*|weights?|lift\w*|bench\w*|squat\w*|deadlift\w*|dumb-?bells?|kettlebells?|reps?|sets?|lighter|heavier|overweight|body"
    r"|lost|gain\w*|put on|caught|bab(?:y|ies)|born)\b", re.I)
#: "Lost 20 pounds on the horses": what is lost or gained there is money; "weighed 40 pounds at the market" is not.
_STAKED = lazy_compile(r"\b(?:lost|los(?:e|es|ing)|gain\w*|won|win|made|bet|blew|staked|put)\b", re.I)
_AT_STAKE = lazy_compile(
    r"\s+(?:on|at|in|from) (?:the |a |my |some )?(?:horses?|dogs|bets?|betting|races|casino|poker|cards|slots|lottery|bingo|shares?|stocks?|sale|deal|market|crypto\w*|investments?)\b", re.I)
#: "It was 12 pounds, paid in cash": how it was paid, said straight after.
_PAID_HOW = lazy_compile(r"\s*[,(-]?\s*(?:paid )?(?:in cash|by card|on (?:my |the )?card|with cash|by cheque)\b", re.I)
#: "45 pounds a time": what is charged for each, which no weight is said by.
_CHARGED_EACH = lazy_compile(r"\s+(?:a|per|each|every) (?:time|session|visit|lesson|class)\b", re.I)
_FED = lazy_compile(r"\b(?:feed\w*|fed|eats?|eating|portions?|dos(?:e|es|ing)|scoops?)\b", re.I)
#: Where one statement ends and the next begins, for what is said of an amount.
_CLAUSE_END = lazy_compile(r"[;!?\n]|[.,](?!\d)|\b(?:and|but|since|because|so|while|when|we|i)\b", re.I)
#: "A 10 pound turkey" is its weight, "30 pounds cat sitting" and "20 pound joint fee" are paid; "of" after either is a weight.
_HEADING = lazy_compile(r"\s*#[^\n]*")
_OF = lazy_compile(r"\s+of\b", re.I)
_A_BAG_OF = lazy_compile(r"(?:\s|-)(?:bags?|sacks?|boxe?s?|tubs?) of\b", re.I)
_BY_WEIGHT = lazy_compile(r"(?:\s|-)(?:bag|sack|turkey|goose|fish|pike|carp|salmon|baby|dog|cat|hammer|ball|weight|plate|joint)s?\b(?! (?:sitting|fees?|hire|account|food|walk\w*)\b)", re.I)


def _is_paid(raw: str, start: int, end: int, beside: str) -> bool:
    """Whether "12 pounds" at `start` is money: what stands before it in its sentence pays, or its own clause does and
    weighs nothing. A word of paying or of weighing elsewhere in the note says nothing about it."""
    if _OF.match(raw, end) or _A_BAG_OF.match(raw, end) or (raw[end - 1] in "dD" and _BY_WEIGHT.match(raw, end)):
        return False
    #: The whole line: one long line is read from its last 400 characters.
    sentence = re.split(r"[;!?\n]|\.(?!\d)", raw[max(0, start - 400):start])[-1]
    before = _CLAUSE_END.split(sentence)[-1]
    after = _CLAUSE_END.split(raw[end:end + 200])[0]
    if _AT_STAKE.match(raw, end) and _STAKED.search(before):
        return True
    if _WEIGHS.search(before):
        return False
    if _PAID_HOW.match(raw, end) or (_CHARGED_EACH.match(raw, end) and not _WEIGHS.search(after) and not _FED.search(before)):
        return True
    heading = _HEADING.match(raw)
    return bool(_PAYS.search(sentence) or (not _WEIGHS.search(after) and _PAYS.search(f"{after} {heading[0] if heading else ''} {beside}")))


def worded_money(text: str, beside: str = "") -> list[tuple[str, float, int, int]]:
    """(sign, amount, start, end) of each sum said in words: "charged 85 pounds", "20 euros", never "5 pounds of flour".
    `beside` is what else says money is meant (the question asked of the text)."""
    found, raw = [], text or ""
    for m in _WORDED.finditer(raw):
        name = m.group(3).lower()
        if name in ("pound", "pounds") and not _is_paid(raw, m.start(), m.end(), beside):
            continue
        found.append((_SIGN_OF[name], float(m.group(1).replace(",", "")) * (1000 if m.group(2) else 1), m.start(), m.end()))
    return found


#: A sum of money: the sign, the figure, "k" or "million".
SUM_OF_MONEY = lazy_compile(
    #: "€1.200,50" and "1.200.000", then "12,50", then "1,200.50".
    r"([$£€¥])\s?(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?(?!\d|[.,]\d)|\d+,\d{1,2}(?!\d|[.,]\d)|\d[\d,]*(?:\.\d+)?)"
    r"((?:k|m|mn|bn|b|tn)\b(?!\s?&)|\s?(?:thousand|grand|mil|million|billion|trillion)\b)?", re.I)
_TIMES = {"k": 1e3, "thousand": 1e3, "grand": 1e3, "m": 1e6, "mn": 1e6, "mil": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9, "tn": 1e12, "trillion": 1e12}


def sum_of(symbol: str, figure: str, times: str | None) -> float:
    """The amount a sum of money says, its thousands marked by commas or, as in much of Europe, by dots: "€1.200" is
    twelve hundred, "£1.459" the price of a litre."""
    if re.fullmatch(r"\d+,\d{1,2}", figure) or "," in figure and figure.rfind(",") > figure.find(".") > -1:
        figure = figure.replace(".", "").replace(",", ".")
    elif figure.count(".") > 1 or symbol == "€" and re.fullmatch(r"\d{1,3}\.\d{3}", figure):
        figure = figure.replace(".", "")
    return float(figure.replace(",", "")) * _TIMES.get((times or "").strip().lower(), 1)


#: What a sum is for each of: "£1,200 a month", "$40/hour".
_FOR_EACH = lazy_compile(r"\s*(?:\b(?:an?|per)|/)\s*(month|week|year|day|hour)\b", re.I)


class RatedSum(NamedTuple):
    """A sum of money where it stands in the text, with what it is for each of ("" when it is one sum)."""

    start: int
    end: int
    said: str
    value: tuple[str, float, str]


def rated_sums(text: str) -> list[RatedSum]:
    out = []
    for found in SUM_OF_MONEY.finditer(text):
        each = _FOR_EACH.match(text, found.end())
        end = each.end() if each else found.end() - (found.group().endswith(","))
        out.append(RatedSum(found.start(), end, text[found.start():end], (found.group(1), sum_of(*found.groups()), each.group(1).lower() if each else "")))
    return out


#: An address, a number to ring (8 to 15 digits in groups, no date) and a formula ("A = P(1 + r/n)"): each is the
#: thing asked for whether or not the note names it "email", "phone" or "formula" (audit 1222).
WRITTEN_SHAPES = {
    "email": lazy_compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}\.[A-Za-z]"),
    "phone": lazy_compile(r"(?<![\w.,/-])(?!\d{4}-\d\d-\d\d)\+?\(?\d(?:[ ()-]{0,2}\d){7,14}(?![\w/])"),
    "formula": lazy_compile(r"[A-Za-z)]\s?=\s?[\w(√π-]"),
    "distance": lazy_compile(r"\d\s?(?:k|kms?|mi|miles?|kilomet(?:re|er)s?|met(?:re|er)s?|m|cm|mm|ft|feet|foot|inch(?:es)?|yards?)\b", re.I),
    "angle": lazy_compile(r"\d\s?(?:°(?!\s?[CF])|degrees?\b)", re.I),
    "weight": lazy_compile(r"\d\s?(?:kgs?|kilos?|g|grams?|lbs?|pounds?|stone|oz|ounces?|tonnes?)\b", re.I),
    #: A colour by its own word, or a paint's or yarn's name after the label ("Paint for the hall: Skimming Stone").
    "colour": lazy_compile(r":\s+[A-Z][a-z]+|\b(?:is|in)\s+[A-Z][a-z]+|\b(?:red|orange|yellow|green|blue|purple|pink|brown|black|white|gr[ae]y|navy|teal|cream|beige|sage)\b"),
}


#: How a length of time is put: "a couple of weeks", "five more days", "2 to 3 months".
_LENGTH_COUNT = r"\d{1,3}|an?|(?:a )?couple(?: of)?|(?:a )?few|half a|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|eighteen|twenty"
_LENGTH_UNIT = r"minute|min|hour|hr|day|week|wk|weekend|fortnight|month|year|yr|decade"
_LENGTH_LONG = {"min": "minute", "hr": "hour", "wk": "week", "weekend": "week", "yr": "year"}
_LENGTH_WORDS = {"a": 1, "an": 1, "half a": 1, "couple": 2, "few": 3, "fifteen": 15, "eighteen": 18, "twenty": 20} | {
    word: n for n, word in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)
}

#: A length of time, in any words around it, but not one that has gone, is somebody's age or is a rate.
_LENGTH_SAID = lazy_compile(
    rf"(?<![\w.,/:$£€])(?:(?:{_LENGTH_COUNT}) ?(?:to|or|-|–) ?)?(?P<n>{_LENGTH_COUNT})(?: more| another| good| full| solid| whole)?[- ]?(?P<unit>{_LENGTH_UNIT})s?\b"
    r"(?!'?s? (?:ago|old|late|early|ahead|notice|earlier|later than|in a row|running|since)\b|[- ]old\b| (?:a|per|every|each) )",
    re.I,
)


def length_said(said: str) -> tuple[int, str] | None:
    """(how many, of what) for the last length of time `said` gives, or None."""
    spans = [m for m in _LENGTH_SAID.finditer(said) if not re.search(r"\b(?:last|past|previous|for the) $", said[: m.start()], re.I)]
    if not spans:
        return None
    n, unit = re.sub(r"^a (?=few|couple)| of$", "", spans[-1].group("n").lower()), spans[-1].group("unit").lower()
    return (int(n) if n.isdigit() else _LENGTH_WORDS[n]), _LENGTH_LONG.get(unit, unit)
