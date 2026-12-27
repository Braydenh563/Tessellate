"""Figures worked by code, with the working shown: averages, shapes, fractions, number facts, interest and patterns.

Each row of `_READERS` is one thing a person asks for and the function that works it out. A formula or a method on its
own ("what's the formula for the volume of a sphere") is answered from the same tables, so the two never disagree.
"""

from __future__ import annotations

import math
import re
import statistics
from collections import Counter
from fractions import Fraction

from tessellate.ai.composer_algebra import decimal, number
from tessellate.ai.composer_request import Request
from tessellate.core.lazyre import kept_rx

_N = r"-?\d{1,12}(?:\.\d{1,8})?"
_NUMBERS = re.compile(rf"(?<![\w.])({_N})(?![\w]|\.\d)")
_BIG = 10**12


def _commas(text: str) -> str:
    """"12,500" as one number, "4, 8" and "2,4,4" as several."""
    return re.sub(r"(?<![\d,])(\d{1,3}(?:,\d{3})+)(?![\d,])", lambda m: m[1].replace(",", ""), text)


def _figures(text: str) -> list[Fraction]:
    return [Fraction(n) for n in _NUMBERS.findall(re.sub(r",(?=\d)", ", ", text))][:200]


def _plain(value: Fraction | float) -> str:
    return number(value) if isinstance(value, Fraction) and value.denominator == 1 else decimal(value).replace("-", "−")


def _set(values: list[Fraction]) -> str:
    return ", ".join(_plain(v) for v in values)


# --- averages ------------------------------------------------------------------

_STATS = re.compile(r"\b(mean|average|median|mode|range|standard deviation|std ?dev|variance)\b")


def _stats(_r: Request, low: str) -> str | None:
    spelled = (m.replace("average", "mean").replace("stddev", "standard deviation").replace("std dev", "standard deviation") for m in _STATS.findall(low))
    kinds = list(dict.fromkeys(spelled))
    values = _figures(low)
    if not kinds or len(values) < 2 or re.search(r"\bbetween\b", low):
        return None
    ordered = sorted(values)
    return "\n\n".join(_one_stat(kind, values, ordered) for kind in kinds)


def _one_stat(kind: str, values: list[Fraction], ordered: list[Fraction]) -> str:
    n, total = len(values), sum(values)
    mean = total / n
    if kind == "mean":
        return f"The mean is **{_plain(mean)}**.\n\nAdd them up ({_plain(total)}), then divide by how many there are ({n})."
    if kind == "median":
        middle = "the middle one" if n % 2 else f"halfway between the two middle ones, {_plain(ordered[n // 2 - 1])} and {_plain(ordered[n // 2])}"
        return f"The median is **{_plain(statistics.median(ordered))}**.\n\nIn order they are {_set(ordered)}, and it is {middle}."
    if kind == "mode":
        top = Counter(values).most_common()
        best = [v for v, c in top if c == top[0][1]]
        if len(best) == len(top) and len(top) > 1:
            return "There is no mode: every value comes up equally often."
        return f"The mode is **{_set(best)}**, which comes up {top[0][1]} times."
    if kind == "range":
        return f"The range is **{_plain(ordered[-1] - ordered[0])}**: the largest, {_plain(ordered[-1])}, less the smallest, {_plain(ordered[0])}."
    squares = sum((v - mean) ** 2 for v in values)
    whole, sample = squares / n, squares / (n - 1)
    if kind == "variance":
        return (f"The variance is **{_plain(whole)}**, or {_plain(sample)} if these are a sample of something larger.\n\n"
                f"The mean is {_plain(mean)}, and the squared distances from it add up to {_plain(squares)}.")
    return (f"The standard deviation is **{decimal(math.sqrt(whole))}**, or {decimal(math.sqrt(sample))} if these are a sample of something larger.\n\n"
            f"1. The mean is {_plain(mean)}.\n2. The squared distances from it add up to {_plain(squares)}.\n"
            f"3. Divide by {n} (by {n - 1} for a sample): {_plain(whole)}.\n4. Take the square root.")


# --- shapes ----------------------------------------------------------------------

#: (what is measured, the shape) -> (formula, the letters it needs in the order people give them, how to work it out, the working)
_PI = math.pi
_SHAPES: dict[tuple[str, str], tuple] = {
    ("area", "circle"): ("A = πr²", ("radius",), lambda r: _PI * r * r, "π × {0}²"),
    ("circumference", "circle"): ("C = 2πr", ("radius",), lambda r: 2 * _PI * r, "2 × π × {0}"),
    ("area", "square"): ("A = s²", ("side",), lambda s: s * s, "{0} × {0}"),
    ("perimeter", "square"): ("P = 4s", ("side",), lambda s: 4 * s, "4 × {0}"),
    ("area", "rectangle"): ("A = l × w", ("length", "width"), lambda a, b: a * b, "{0} × {1}"),
    ("perimeter", "rectangle"): ("P = 2(l + w)", ("length", "width"), lambda a, b: 2 * (a + b), "2 × ({0} + {1})"),
    ("area", "triangle"): ("A = ½ × b × h", ("base", "height"), lambda b, h: b * h / 2, "½ × {0} × {1}"),
    ("area", "parallelogram"): ("A = b × h", ("base", "height"), lambda b, h: b * h, "{0} × {1}"),
    ("area", "trapezium"): ("A = ½(a + b)h", ("parallel side", "other parallel side", "height"), lambda a, b, h: (a + b) * h / 2, "½ × ({0} + {1}) × {2}"),
    ("volume", "sphere"): ("V = ⁴⁄₃πr³", ("radius",), lambda r: 4 * _PI * r**3 / 3, "4/3 × π × {0}³"),
    ("surface area", "sphere"): ("A = 4πr²", ("radius",), lambda r: 4 * _PI * r * r, "4 × π × {0}²"),
    ("volume", "cube"): ("V = s³", ("side",), lambda s: s**3, "{0} × {0} × {0}"),
    ("surface area", "cube"): ("A = 6s²", ("side",), lambda s: 6 * s * s, "6 × {0}²"),
    ("volume", "cuboid"): ("V = l × w × h", ("length", "width", "height"), lambda a, b, c: a * b * c, "{0} × {1} × {2}"),
    ("volume", "cylinder"): ("V = πr²h", ("radius", "height"), lambda r, h: _PI * r * r * h, "π × {0}² × {1}"),
    ("surface area", "cylinder"): ("A = 2πr(r + h)", ("radius", "height"), lambda r, h: 2 * _PI * r * (r + h), "2 × π × {0} × ({0} + {1})"),
    ("volume", "cone"): ("V = ⅓πr²h", ("radius", "height"), lambda r, h: _PI * r * r * h / 3, "1/3 × π × {0}² × {1}"),
    ("volume", "pyramid"): ("V = ⅓ × base area × h", ("base area", "height"), lambda b, h: b * h / 3, "1/3 × {0} × {1}"),
}
_ALSO = {"trapezoid": "trapezium", "box": "cuboid", "rectangular prism": "cuboid", "ball": "sphere", "room": "rectangle", "garden": "rectangle",
         "tube": "cylinder"}
_UNIT = re.compile(r"\d\s*(cm|mm|km|metres?|meters?|m|inches|inch|feet|foot|ft|yards?|miles?)\b")
_SHORT_UNIT = {"metre": "m", "metres": "m", "meter": "m", "meters": "m", "inch": "in", "inches": "in", "foot": "ft", "feet": "ft"}


def _shape(r: Request, low: str) -> str | None:
    for said, shape in _ALSO.items():
        low = kept_rx(rf"\b{said}\b").sub(shape, low)
    what, shape = _measured(low)
    if (what, shape) not in _SHAPES:
        return None
    formula, needs, work, shown = _SHAPES[what, shape]
    sizes, halved = _sizes(low, needs)
    if len(sizes) != len(needs) or min(sizes) <= 0 or max(sizes) > 1e9:
        # A formula card answers the question asked, never words the person handed over to be worked on.
        return _formula(what, shape, formula, needs) if not r.given and (not sizes or "formula" in low) else None
    lead = f"The {what} is **{decimal(work(*sizes))}{_unit_said(low, what)}**."
    half = f"The radius is half the diameter: {decimal(sizes[0])}.\n\n" if halved else ""
    return f"{lead}\n\n{half}The formula is {formula}, so here it is {shown.format(*(decimal(s) for s in sizes))}."


def _measured(low: str) -> tuple[str, str]:
    """(what is asked for, the shape), each empty when none is named."""
    what = next((w for w in ("surface area", "circumference", "perimeter", "volume", "area") if kept_rx(rf"\b{w}\b").search(low)), "")
    shape = next((s for (_w, s) in _SHAPES if kept_rx(rf"\b{s}s?\b").search(low)), "")
    return ("circumference" if (what, shape) == ("perimeter", "circle") else what), shape


def _sizes(low: str, needs: tuple) -> tuple[list[float], bool]:
    """(the measurements given, whether a diameter was halved), with units set apart and "2 x 3" read as two numbers."""
    spaced = re.sub(r"(?<=\d)(?=[cmk]?m\b|ft\b|in\b)", " ", low)
    sizes = [float(v) for v in _figures(re.sub(r"(?<=\d)\s*(?:x|×|by)\s*(?=\d)", " by ", spaced))]
    halved = bool("radius" in needs and re.search(r"\bdiameter\b", low) and sizes)
    if halved:
        sizes[0] /= 2
    return sizes, halved


def _unit_said(low: str, what: str) -> str:
    unit = _UNIT.search(low)
    power = {"volume": "³", "area": "²", "surface area": "²"}.get(what, "")
    return f" {_SHORT_UNIT.get(unit[1], unit[1])}{power}" if unit else ""


def _formula(what: str, shape: str, formula: str, needs: tuple) -> str:
    letters = list(dict.fromkeys(re.findall(r"[a-z]", formula.split("=")[1]))) if "base area" not in formula else ["h"]
    named = " and ".join(f"{a} is the {b}" for a, b in zip(letters, needs)) if len(letters) == len(needs) else "h is the height"
    named = "a and b are the parallel sides and h is the height" if shape == "trapezium" else named
    size = {"radius": 3, "side": 4, "length": 5, "width": 3, "base": 6, "height": 4, "parallel side": 3, "other parallel side": 5, "base area": 9}
    sizes = [size[n] for n in needs]
    _f, _n, work, shown = _SHAPES[what, shape]
    given = " and ".join(f"{n} {s}" for n, s in zip(needs, sizes))
    return f"**{formula}**, where {named}.\n\nFor example, with {given}: {shown.format(*sizes)} = {decimal(work(*sizes))}.".replace("= about", "≈")


def _right_triangle(_r: Request, low: str) -> str | None:
    sizes = _figures(low)
    if not re.search(r"\bhypotenuse\b|\bright[- ]?(?:angled )?triangle\b|\bpythag", low) or len(sizes) != 2 or min(sizes) <= 0:
        return None
    a, b = sizes
    if re.search(r"hypotenuse (?:is |of |= ?)?\d", low) and not re.search(r"(?:find|what|whats|length of) .*hypotenuse of", low):
        long = Fraction(re.search(rf"hypotenuse (?:is |of |= ?)?({_N})", low)[1])
        short = b if long == a else a
        if long <= short:
            return "That triangle cannot exist: the hypotenuse is always the longest side."
        return (f"The other side is **{decimal(math.sqrt(long**2 - short**2))}**.\n\n"
                f"a² = c² − b², so here a² = {_plain(long**2)} − {_plain(short**2)} = {_plain(long**2 - short**2)}, and its square root is the side.")
    return (f"The hypotenuse is **{decimal(math.sqrt(a * a + b * b))}**.\n\n"
            f"By Pythagoras, c² = a² + b² = {_plain(a)}² + {_plain(b)}² = {_plain(a * a)} + {_plain(b * b)} = {_plain(a * a + b * b)}. "
            "The square root of that is the hypotenuse.")


# --- fractions -------------------------------------------------------------------

_FRACTION_SUM = re.compile(
    r"(?<![\d/.])(\d{1,6})\s*/\s*(\d{1,6})\s*([-+*/x×÷−]|plus|minus|times|of|divided by|take away)\s*(\d{1,6})\s*/\s*(\d{1,6})(?![\d/])")
_ONE_FRACTION = re.compile(r"(?<![\d/.])(\d{1,9})\s*/\s*(\d{1,9})(?![\d/])")


def _fraction_sum(_r: Request, low: str) -> str | None:
    found = _FRACTION_SUM.search(low)
    if not found or not int(found[2]) or not int(found[5]):
        return None
    a, b, sign, c, d = int(found[1]), int(found[2]), found[3], int(found[4]), int(found[5])
    one, two = Fraction(a, b), Fraction(c, d)
    if sign in ("+", "plus", "-", "−", "minus", "take away"):
        plus = sign in ("+", "plus")
        made, under = one + two if plus else one - two, math.lcm(b, d)
        top, other = a * under // b, c * under // d
        whole = top + other if plus else top - other
        steps = [f"Give both the same bottom number, {under}: {top}/{under} and {other}/{under}"] if b != d else ["The bottom numbers already match"]
        steps.append(f"{'Add' if plus else 'Take away'} the top numbers: {whole}/{under}")
        raw = (whole, under)
    elif sign in ("*", "x", "×", "times", "of"):
        made, raw = one * two, (a * c, b * d)
        steps = [f"Multiply the tops and multiply the bottoms: {a * c}/{b * d}"]
    else:
        if not c:
            return "Nothing can be divided by 0."
        made, raw = one / two, (a * d, b * c)
        steps = [f"Dividing by a fraction is multiplying by it upside down: {a}/{b} × {d}/{c}", f"Multiply across: {a * d}/{b * c}"]
    if raw != (made.numerator, made.denominator):
        steps.append(f"Simplify: {number(made)}")
    return f"**{_mixed(made)}**\n\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))


def _mixed(value: Fraction) -> str:
    if value.denominator == 1 or value < 0:
        return number(value, both=value.denominator != 1)
    whole, rest = divmod(value.numerator, value.denominator)
    other = f"{whole} {rest}/{value.denominator}, or " if whole else ""
    return f"{number(value)}" + f" ({other}{decimal(value)})"


def _one_fraction(_r: Request, low: str) -> str | None:
    found = _ONE_FRACTION.search(low)
    if not found or not int(found[2]):
        return None
    top, under = int(found[1]), int(found[2])
    value = Fraction(top, under)
    if re.search(r"\b(?:simplify|simplified|simplest|lowest terms|reduce)\b", low):
        common = math.gcd(top, under)
        if common == 1:
            return f"{top}/{under} is already in its simplest form."
        return f"**{number(value)}**\n\n{common} divides both {top} and {under}, so divide the top and the bottom by it."
    if re.search(r"\bpercent(?:age)?\b|%", low):
        return f"{top}/{under} is **{decimal(value * 100)}%**: {top} ÷ {under} = {decimal(value, 6)}, and times 100 for the percentage."
    return None


def _to_fraction(_r: Request, low: str) -> str | None:
    if len(re.findall(_N, low)) != 1:  # "45 out of 60 as a percentage" is not 45 as one
        return None
    found = re.search(rf"({_N})\s*(%|percent)?.*\b(?:as|to|into|in) (?:a |its )?(?:simplest )?(fraction|decimal|percent(?:age)?|%)", low)
    if not found or "/" in low:
        return None
    value, target = Fraction(found[1]), found[3]
    if found[2]:
        if target == "decimal":
            return f"{found[1]}% is **{decimal(value / 100, 8)}**: divide by 100."
        return f"{found[1]}% is **{number(value / 100)}**: write it over 100, then simplify." if target == "fraction" else None
    if target == "fraction" and "." in found[1]:
        places = len(found[1].split(".")[1])
        return (f"{found[1]} is **{number(value)}**.\n\nIt has {places} decimal place{'s' * (places > 1)}, so write it as "
                f"{found[1].replace('.', '').lstrip('0') or 0}/{10**places}, "
                f"then divide the top and bottom by {math.gcd(int(value * 10**places), 10**places)}.")
    return f"{found[1]} is **{decimal(value * 100, 6)}%**: multiply by 100." if target.startswith(("percent", "%")) else None


# --- number facts ------------------------------------------------------------------


def _prime_parts(n: int) -> list[int]:
    out, d = [], 2
    while d * d <= n:
        while n % d == 0:
            out.append(d)
            n //= d
        d += 1 if d == 2 else 2
    return [*out, n] if n > 1 else out


def _as_powers(parts: list[int]) -> str:
    from tessellate.ai.composer_algebra import power

    return " × ".join(f"{p}{power('', c) if c > 1 else ''}" for p, c in sorted(Counter(parts).items()))


def _number_facts(_r: Request, low: str) -> str | None:
    whole = [int(n) for n in re.findall(r"(?<![\w.])\d{1,12}(?![\w.]|\.\d)", low)]
    if not whole or max(whole) > _BIG:
        return None
    if len(whole) == 1:
        return _facts_of(whole[0], low)
    if min(whole) < 1 or len(whole) > 12:
        return None
    if re.search(r"\b(?:lcm|lowest common multiple|least common multiple|lowest common denominator)\b", low):
        lead = f"The lowest common multiple of {_joined(whole)} is **{math.lcm(*whole):,}**.\n\n"
        return lead + _parts_said(whole) + "\n\nTake the highest power of each prime and multiply them."
    if re.search(r"\b(?:gcd|hcf|gcf|highest common factor|greatest common (?:divisor|factor))\b", low):
        lead = f"The highest common factor of {_joined(whole)} is **{math.gcd(*whole):,}**.\n\n"
        return lead + _parts_said(whole) + "\n\nMultiply the primes they share."
    return None


def _joined(values: list[int]) -> str:
    return ", ".join(map(str, values[:-1])) + f" and {values[-1]}"


def _parts_said(values: list[int]) -> str:
    return "\n".join(f"- {v} = {_as_powers(_prime_parts(v)) or '1'}" for v in values)


def _facts_of(n: int, low: str) -> str | None:
    """The first fact asked about one whole number that this number is in range for."""
    for pattern, fits, say in _FACTS:
        if (found := pattern.search(low)) and fits(n):
            return say(n, low, found)
    return None


def _prime_factors(n: int, _low: str, _found: re.Match) -> str | None:
    if n <= 1:
        return None
    return f"**{n} = {_as_powers(_prime_parts(n))}**" + (", so it is prime." if len(_prime_parts(n)) == 1 else "")


def _primality(n: int, _low: str, _found: re.Match) -> str:
    parts = _prime_parts(n)
    if n < 2:
        return f"No. {n} is not prime: a prime has exactly two factors, 1 and itself."
    if len(parts) != 1:
        return f"No, **{n} is not prime**: it is {parts[0]} × {n // parts[0]}."
    if n <= 3:
        return f"Yes, **{n} is prime**."
    return f"Yes, **{n} is prime**. No whole number from 2 to {math.isqrt(n)} divides it, and there is no need to look past its square root."


def _factors(n: int, _low: str, _found: re.Match) -> str:
    small = [d for d in range(1, math.isqrt(n) + 1) if n % d == 0]
    return f"The factors of {n} are **{', '.join(map(str, sorted({*small, *(n // d for d in small)})))}**."


def _times_table(n: int, _low: str, _found: re.Match) -> str:
    return f"**The {n} times table**\n\n" + "\n".join(f"- {i} × {n} = {i * n}" for i in range(1, 13))


def _in_roman(n: int, _low: str, _found: re.Match) -> str:
    return f"{n} in Roman numerals is **{_roman(n)}**."


def _in_base(n: int, low: str, found: re.Match) -> str | None:
    """The number in binary, hex or octal, unless the request converts from binary."""
    if re.search(r"\bfrom\b|binary (?:number )?\d", low):
        return None
    base = {"b": "b", "h": "X", "o": "o"}[found[1][0]]
    return f"{n} in {found[1]} is **{format(n, base)}**."


#: (what is asked, the numbers it applies to, what says it), tried in this order.
_FACTS = (
    (re.compile(r"\bprime factors?\b|\bprime factori[sz]ation\b|\bproduct of (?:its )?primes?\b"), lambda n: True, _prime_factors),
    (re.compile(r"\bprime\b(?! ministers?\b)"), lambda n: True, _primality),
    (re.compile(r"\b(?:factors|divisors) of\b"), lambda n: 0 < n <= 10**9, _factors),
    (re.compile(r"\b(?:times tables?|multiplication table)\b"), lambda n: n <= 1000, _times_table),
    (re.compile(r"\b(?:roman numerals?)\b"), lambda n: 0 < n < 4000, _in_roman),
    (re.compile(r"\b(binary|hex(?:adecimal)?|octal)\b"), lambda n: True, _in_base),
)


def _roman(n: int) -> str:
    out = ""
    marks = ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"),
             (4, "IV"), (1, "I"))
    for size, mark in marks:
        out, n = out + mark * (n // size), n % size
    return out


def _from_binary(_r: Request, low: str) -> str | None:
    found = re.search(
        r"\b(?:binary (?:number )?([01]{2,40})\b.*|([01]{2,40}) (?:from |in )?binary) (?:to|in|as) (?:decimal|denary|base 10|a number)", low)
    return f"{found[1] or found[2]} in decimal is **{int(found[1] or found[2], 2):,}**." if found else None


# --- roots, powers, logs --------------------------------------------------------------


def _log(_r: Request, low: str) -> str | None:
    found = (re.search(rf"\blog(?:arithm)?\s*(?:\(?base\s*|_)(\d{{1,6}})\)?\s*(?:of\s*)?\(?({_N})", low)
             or re.search(rf"\blog(?:arithm)?\s*(?:of\s*)?\(?({_N})\)?\s*(?:to |in )?(?:the )?base\s*(\d{{1,6}})", low))
    if found:
        base, value = (found[1], found[2]) if "base" not in low.split(found[2])[-1] or low.index("base") < low.index(found[2]) else (found[2], found[1])
    elif found := re.search(rf"\b(log|ln)\s*(?:of\s*)?\(?({_N})\b", low):
        base, value = ("10" if found[1] == "log" else "e"), found[2]
    else:
        return None
    size = float(value)
    if size <= 0 or base == "1":
        return "That logarithm does not exist: a logarithm needs a positive number, and a base that is not 1."
    made = math.log(size) if base == "e" else math.log(size, int(base))
    if base != "e" and abs(made - round(made)) < 1e-9:
        from tessellate.ai.composer_algebra import power

        return f"**{round(made)}**, because {base}{power('', round(made)) if round(made) not in (0, 1) else '¹' if round(made) else '⁰'} = {value}."
    return f"**{decimal(made)}**: {base} to that power is {value}."


def _power(_r: Request, low: str) -> str | None:
    found = re.search(r"(?<![\w.])(\d{1,6}(?:\.\d{1,4})?)\s*(?:\^|\*\*|to the power (?:of )?)\s*(-?\d{1,3})(?![\w.])", low)
    if not found or re.search(r"[a-z]\s*[-+*/]|[-+*/=]\s*\d.*\^", low.replace("^", "", 1)):
        return None
    if re.search(r"[-+*/×]\s*[\d(]", low[found.end():]) or re.search(r"\d\s*[-+*/×]\s*$", low[:found.start()]):
        return None
    base, by = Fraction(found[1]), int(found[2])
    if not base and by < 0 or abs(by) * len(found[1]) > 400:
        return None
    made = base**by
    if by < 0:
        return f"**{number(made)}**" + f", which is {decimal(made, 8)}. A negative power is 1 over the positive one."
    shown = f"{made.numerator:,}" if made.denominator == 1 else decimal(made, 8)
    return f"**{shown}**" + (f"\n\n{' × '.join([found[1]] * by)}" if 2 <= by <= 6 else "")


# --- money and change --------------------------------------------------------------------

_MONEY = re.compile(r"[$£€]")


def _interest(_r: Request, low: str) -> str | None:
    return interest(low)


def interest(low: str) -> str | None:
    if "interest" not in low or not (given := _loan(low)):
        return None
    p, r, t, span = given
    sign = (_MONEY.search(low) or [""])[0]
    if "simple" in low:
        return _simple_interest(sign, p, r, t)
    return _compound_interest(low, sign, p, r, t, span)


def _loan(low: str) -> tuple[float, float, float, str] | None:
    """(amount, yearly rate, years, the time as it was said), or None when one is missing."""
    rate = re.search(r"(\d{1,3}(?:\.\d{1,4})?)\s*(?:%|percent)", low)
    years = re.search(r"(\d{1,3}(?:\.\d)?)\s*(years?|yrs?|months?)", low)
    rest = low.replace(rate[0], " ", 1).replace(years[0], " ", 1) if rate and years else ""
    start = _figures(_commas(rest))
    if not start or start[0] <= 0:
        return None
    t = float(years[1]) / (12 if years[2].startswith("mo") else 1)
    return float(start[0]), float(rate[1]) / 100, t, f"{years[1]} {years[2]}"


def _simple_interest(sign: str, p: float, r: float, t: float) -> str:
    extra = p * r * t
    return (f"The interest is **{sign}{extra:,.2f}**, which makes {sign}{p + extra:,.2f} in all.\n\n"
            f"Simple interest is the amount × the rate × the years: {p:g} × {r:g} × {t:g}.")


def _compound_interest(low: str, sign: str, p: float, r: float, t: float, span: str) -> str | None:
    often, word = next(((n, w) for w, n in (("monthly", 12), ("quarterly", 4), ("daily", 365), ("weekly", 52)) if w in low), (1, "yearly"))
    try:
        total = p * (1 + r / often) ** (often * t)
    except OverflowError:
        return None
    table = ""
    if often == 1 and t == int(t) and 1 < t <= 10:
        table = "\n\n| Year | Total |\n|---|---|\n" + "\n".join(f"| {y} | {sign}{p * (1 + r) ** y:,.2f} |" for y in range(1, int(t) + 1))
    return (f"After {span} you have **{sign}{total:,.2f}**, so the interest is {sign}{total - p:,.2f}.\n\nThe formula is A = P(1 + r/n)^(nt): "
            f"{p:g} × (1 + {r:g}{f'/{often}' if often > 1 else ''})^{often * t:g}, with interest added {word}.{table}")


def _change(_r: Request, low: str) -> str | None:
    if not re.search(r"\b(?:percent(?:age)?|%)", low) or not re.search(
            r"\b(?:went|gone|rose|fell|dropped|increased?|decreased?|change[ds]?|grew|from)\b", low):
        return None
    found = (re.search(rf"\bfrom [$£€]?({_N}) to [$£€]?({_N})", _commas(low))
             or re.search(rf"\bwas [$£€]?({_N}).*?\b(?:now|is) [$£€]?({_N})", _commas(low)))
    if not found or not Fraction(found[1]):
        return None
    a, b = Fraction(found[1]), Fraction(found[2])
    by = (b - a) / a * 100
    way = "increase" if by > 0 else "decrease"
    if not by:
        return "There is no change: both are the same."
    return f"That is {'an' if by > 0 else 'a'} **{way} of {_plain(abs(by))}%**.\n\nThe change is {_plain(abs(b - a))}. Divide it by where it started, {_plain(a)}, and multiply by 100."


def _shared(_r: Request, low: str) -> str | None:
    found = re.search(r"\b(?:share|split|divide)\s+[$£€]?(\d{1,9}(?:\.\d{1,2})?)\b.*?\bratio\s+(?:of\s+)?(\d{1,5}(?:\s*:\s*\d{1,5}){1,5})",
                      _commas(low))
    if not found:
        return None
    parts = [int(p) for p in found[2].split(":")]
    if not sum(parts):
        return None
    each = Fraction(found[1]) / sum(parts)
    shares = " : ".join(_plain(each * p) for p in parts)
    return f"**{shares}**\n\nThere are {sum(parts)} parts, so one part is {_plain(each)}. Multiply that by {', '.join(map(str, parts))}."


# --- chance, lines and patterns ------------------------------------------------------------

_WORD_COUNT = {"a": 1, "an": 1, "one": 1, "two": 2, "both": 2, "three": 3, "four": 4, "five": 5}
_CHANCES = (
    (re.compile(r"\b(two|three|four|five|a|one|double|\d) (?:sixes|six|6s|ones|fives|fours|threes|twos)\b(?=.*|$)"), Fraction(1, 6), "rolls of a die"),
    (re.compile(r"\b(two|three|four|five|a|one|\d) (?:heads?|tails?)\b"), Fraction(1, 2), "coin flips"),
)


def _chance(_r: Request, low: str) -> str | None:
    if not re.search(r"\b(?:probability|chances?|odds|likely|likelihood)\b", low):
        return None
    if not re.search(r"\b(?:roll\w*|dice|die|flip\w*|coins?|toss\w*|card|deck|draw\w*|getting)\b", low):
        return None
    if re.search(r"\b(?:card|deck)\b", low):
        return _card(low)
    if total := re.search(r"\b(?:total|sum) (?:of |is )?(\d{1,2})\b|\b(\d{1,2}) (?:with|on|from) (?:two|2) dice", low):
        return _dice_total(int(total[1] or total[2]))
    return _repeats(low)


def _dice_total(want: int) -> str:
    ways = sum(1 for a in range(1, 7) for b in range(1, 7) if a + b == want)
    return f"**{_odds(Fraction(ways, 36))}**\n\nTwo dice can land 36 ways, and {ways} of them add up to {want}."


def _repeats(low: str) -> str | None:
    """The same face or side several times over, as in "two sixes" or "three heads"."""
    for pattern, each, what in _CHANCES:
        if (found := pattern.search(low)) and not re.search(r"at least|\bin \d|out of", low):
            n = 2 if found[1] == "double" else _WORD_COUNT.get(found[1]) or int(found[1])
            return _all_of(n, each, what) if 1 <= n <= 9 else None
    return None


def _all_of(n: int, each: Fraction, what: str) -> str:
    if n == 1:
        return f"**{_odds(each)}**\n\nOne of {each.denominator} equal outcomes is the one you want."
    shown = " × ".join([number(each)] * n)
    why = f"Each has a chance of {number(each)} and does not affect the others, so multiply: {shown}."
    return f"**{_odds(each**n)}** for {n} {what}.\n\n{why}"


def _odds(value: Fraction) -> str:
    return f"{number(value)}, or {decimal(value * 100, 2)}%"


def _card(low: str) -> str | None:
    counts = (("face card", 12), ("red", 26), ("black", 26), ("heart", 13), ("spade", 13), ("club", 13), ("diamond", 13), ("ace", 4), ("king", 4),
              ("queen", 4), ("jack", 4))
    named = [(w, n) for w, n in counts if re.search(rf"\b{w}s?\b", low)]
    if len(named) != 1:
        return None
    word, n = named[0]
    return f"**{_odds(Fraction(n, 52))}**\n\nA full deck has 52 cards and {n} of them are {word}{'' if word in ('red', 'black') else 's'}."


def _choices(_r: Request, low: str) -> str | None:
    found = re.search(r"\b(\d{1,3}) (?:choose|c) (\d{1,3})\b", low) or re.search(
        r"\bways (?:to |of |can (?:i|you) )(?:choos\w*|pick\w*|select\w*) (\d{1,3}) .*?(?:from|out of|of) (\d{1,3})\b", low)
    if not found:
        return None
    n, k = sorted((int(found[1]), int(found[2])), reverse=True)
    if n > 200:
        return None
    return f"**{math.comb(n, k):,}** ways, when the order does not matter: {n}! ÷ ({k}! × {n - k}!).\n\nIf the order matters there are {math.perm(n, k):,}."


def _points(_r: Request, low: str) -> str | None:
    pairs = re.findall(rf"\(\s*({_N})\s*,\s*({_N})\s*\)", low)
    if len(pairs) != 2:
        return None
    (x1, y1), (x2, y2) = [(Fraction(a), Fraction(b)) for a, b in pairs]
    if re.search(r"\bdistance\b", low):
        square = (x2 - x1) ** 2 + (y2 - y1) ** 2
        return f"The distance is **{decimal(math.sqrt(square))}**.\n\nIt is √((x₂ − x₁)² + (y₂ − y₁)²) = √{_plain(square)}."
    if re.search(r"\bmid-?point\b", low):
        middle = f"({number((x1 + x2) / 2)}, {number((y1 + y2) / 2)})"
        return f"The midpoint is **{middle}**: the average of the two x values and the average of the two y values."
    if not re.search(r"\b(?:gradient|slope|line|equation)\b", low):
        return None
    if x1 == x2:
        return f"The line is vertical, x = {number(x1)}, so its gradient is not defined."
    m = (y2 - y1) / (x2 - x1)
    from tessellate.ai.composer_algebra import said

    return (f"The gradient is **{number(m, both=True)}**.\n\nIt is the change in y over the change in x: "
            f"({number(y2)} − {number(y1)}) / ({number(x2)} − {number(x1)}). The line is y = {said({1: m, 0: y1 - m * x1})}.")


def _pattern(_r: Request, low: str) -> str | None:
    if not re.search(r"\b(?:next (?:number|term|two|three)|what comes next|whats next|what's next|sequence|pattern)\b", low):
        return None
    values = _figures(low)
    if len(values) < 3:
        return None
    gaps = [b - a for a, b in zip(values, values[1:])]
    return (_steady_gap(values, gaps) or _steady_ratio(values) or _sum_of_two(values) or _second_gap(values, gaps)
            or "No simple rule fits those: the gaps, the ratios and the sums of neighbours all vary. A few more terms would help.")


def _steady_gap(values: list[Fraction], gaps: list[Fraction]) -> str | None:
    if len(set(gaps)) != 1:
        return None
    way = "more" if gaps[0] > 0 else "less"
    return (f"**{_plain(values[-1] + gaps[0])}** comes next: each number is {_plain(abs(gaps[0]))} {way} than the one before.\n\n"
            f"The nth term is {_nth(gaps[0], values[0])}.")


def _steady_ratio(values: list[Fraction]) -> str | None:
    if not all(values) or len({b / a for a, b in zip(values, values[1:])}) != 1:
        return None
    by = values[1] / values[0]
    return f"**{_plain(values[-1] * by)}** comes next: each number is {number(by)} times the one before."


def _sum_of_two(values: list[Fraction]) -> str | None:
    """Fibonacci-like: each term is the two before it added together."""
    if len(values) <= 3 or not all(c == a + b for a, b, c in zip(values, values[1:], values[2:])):
        return None
    return f"**{_plain(values[-1] + values[-2])}** comes next: each number is the two before it added together, as in the Fibonacci sequence."


def _second_gap(values: list[Fraction], gaps: list[Fraction]) -> str | None:
    """Gaps that themselves change by the same amount each time."""
    second = {b - a for a, b in zip(gaps, gaps[1:])}
    if len(gaps) <= 2 or len(second) != 1:
        return None
    step = second.pop()
    way = "larger" if step > 0 else "smaller"
    return f"**{_plain(values[-1] + gaps[-1] + step)}** comes next: the gaps are {_set(gaps)}, and each gap is {_plain(abs(step))} {way} than the last."


def _nth(gap: Fraction, first: Fraction) -> str:
    from tessellate.ai.composer_algebra import said

    return said({1: gap, 0: first - gap}, "n")


_TRIG = re.compile(r"\b(sin|cos|tan|sine|cosine|tangent)\s*(?:of\s*)?\(?(-?\d{1,4}(?:\.\d{1,3})?)\)?\s*(degrees?|°|rad(?:ians?)?)?")
_EXACT = {("sin", 30): "1/2", ("sin", 45): "√2/2", ("sin", 60): "√3/2", ("cos", 30): "√3/2", ("cos", 45): "√2/2", ("cos", 60): "1/2",
          ("tan", 30): "√3/3", ("tan", 60): "√3"}


def _trig(_r: Request, low: str) -> str | None:
    found = _TRIG.search(low)
    if not found or re.search(r"[a-z]\s*=", low):
        return None
    name, size = found[1][:3], float(found[2])
    radians = (found[3] or "").startswith("rad")
    if name == "tan" and not radians and size % 180 == 90:
        return f"tan {found[2]}° is not defined: the tangent grows without limit there."
    made = getattr(math, name)(size if radians else math.radians(size))
    exact = "" if radians else _EXACT.get((name, size), "")
    lead = f"**{exact}**, which is {decimal(made)}" if exact and decimal(made).startswith("about") else f"**{decimal(made)}**"
    return f"{name} {found[2]}{' radians' if radians else '°'} is {lead}."


def _long_division(_r: Request, low: str) -> str | None:
    found = re.search(r"(\d{1,9})\s*(?:÷|/|divided by)\s*(\d{1,5})\b", low)
    if not found or not int(found[2]) or not re.search(r"\blong division\b|\bstep|\bworking\b|\bhow (?:do|to)\b", low):
        return None
    top, by = found[1], int(found[2])
    left, steps = 0, []
    for digit in top:
        now = left * 10 + int(digit)
        times = now // by
        if steps or times:
            opening = f"Bring down {digit} to make {now}: {by} goes in" if steps else f"{by} goes into {now}"
            steps.append(f"{opening} {times} time{'s' * (times != 1)} ({times * by}), leaving {now - times * by}")
        left = now - times * by
    whole = int(top) // by
    rest = f" remainder {left}, or {decimal(Fraction(int(top), by))}" if left else ""
    return f"{top} ÷ {by} = **{whole}{rest}**\n\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))


_READERS = (_interest, _change, _stats, _points, _right_triangle, _shape, _fraction_sum, _to_fraction, _one_fraction, _from_binary, _long_division,
            _number_facts, _log, _power, _shared, _chance, _choices, _pattern, _trig)


def answer(request: Request) -> str | None:
    low = " ".join(request.raw.lower().replace("−", "-").split())
    if len(low) > 1200:
        return None
    for reader in _READERS:
        try:
            if made := reader(request, low):
                return made
        except (ZeroDivisionError, OverflowError, ValueError):
            continue
    return None
