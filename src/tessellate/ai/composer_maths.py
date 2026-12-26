"""Maths worked by code, with its steps: equations, factorising, expanding, calculus and simultaneous equations.

Every number here is computed (`ai/composer_algebra.py`), never recalled: each answer to an equation is put back into it before
it is said. Figures, shapes and number facts are `composer_maths_figures`. Practice questions are made here too, with their answers underneath.
"""

from __future__ import annotations

import math
import random
import re
from fractions import Fraction

from tessellate.ai import composer_algebra as algebra, composer_ideas, composer_known, composer_reference as reference
from tessellate.ai.composer_algebra import NotAlgebra, Poly, decimal, number, polynomial, said
from tessellate.ai.composer_request import Request

_LEAD = re.compile(
    r"^(?:(?:hey|hi|please|pls|is|does|so|then|if|check(?: that| if)?|show me|show|give me|explain|teach me|what are|whats|what's|what is|find|work out"
    r"|help me|can you|how do i|how do you|how to|how would i)\s+)*(?:the\s+)?(?:steps?\s+(?:to|for|of)\s+)?"
    r"(?:solv(?:e|ing)?|slove|find|work(?:ing)? out|calculate|evaluate)?\s*(?:the\s+)?"
    r"(?:roots? of|zeros of|solutions? (?:of|to)|equations?|simultaneous equations?|for [a-z](?: (?:in|if|when|where)|\s*:|,))?\s*:?\s*", re.I)
_SYMBOL = re.compile(r"[=^²³]|\d\s*[a-z]\b|\b[a-z]\s*[-+*/=]|\)\s*\(", re.I)
_FOR = re.compile(
    r"[\s,]+(?:for [a-z]|step by step|with steps?|showing (?:the |your )?(?:steps?|working)|and show (?:me )?(?:the |your )?(?:steps?|working)"
    r"|and explain.*|pls|plz|please|thanks|thank you)$", re.I)


def _stripped(text: str) -> str:
    text = " ".join(text.split()).rstrip("?.! ")
    while (cut := _FOR.sub("", text).rstrip("?.!, ")) != text:
        text = cut
    return _LEAD.sub("", text, count=1).strip() if _SYMBOL.search(text) else text


def answer(request: Request) -> str | None:
    text = " ".join(request.raw.split())
    if len(text) > 300:
        return None
    for reader in (_calculus, _reshaped, _equations):
        try:
            if made := reader(request, text):
                return made
        except (NotAlgebra, ZeroDivisionError, OverflowError):
            continue
    return None


# --- equations ------------------------------------------------------------------


def _equations(_request: Request, text: str) -> str | None:
    if "=" not in text and " equals " not in text.lower():
        return None
    body = re.sub(r"\bequals\b", "=", _stripped(text), flags=re.I)
    if two := _two_equations(body):
        return _pair(*two)
    body = re.split(r"\s+(?:then|and then|,)\s+", body)[0]
    return _single(body) if body.count("=") == 1 else None


def _two_equations(body: str) -> list[str] | None:
    """The two halves of a simultaneous pair, or None when the text is not one."""
    split = re.split(r"\s*(?:,|;|\band\b|\bthen\b|\n)\s*(?=[^,;]*=)", body, flags=re.I)
    return split if len(split) == 2 and all(s.count("=") == 1 for s in split) else None


def _single(body: str) -> str | None:
    """One equation: checked when it has no letter, otherwise solved."""
    left, right = body.split("=")
    a, letter = polynomial(left)
    b, other = polynomial(right)
    if not (set(a) | set(b)) - {0}:
        return _checked(a, b, left, right)
    if set(a) - {0} and set(b) - {0} and letter != other:
        return None
    return _solved(a, b, letter if set(a) - {0} else other, left, right)


def _solved(a: Poly, b: Poly, letter: str, left: str, right: str) -> str | None:
    """The equation a = b worked by the method its degree calls for."""
    whole = {k: v for k in {*a, *b} if (v := a.get(k, Fraction(0)) - b.get(k, Fraction(0)))}
    degree = max(whole, default=0)
    if degree == 0:
        return "Every value works: the two sides are the same." if not whole else "No value works: the letters cancel and the two sides are never equal."
    if degree == 1:
        return _linear(a, b, letter, _shown(left), _shown(right))
    return _quadratic(whole, letter, set(b) != {0} or bool(b.get(0))) if degree == 2 else _higher(whole, letter)


def _checked(a: Poly, b: Poly, left: str, right: str) -> str:
    x, y = a.get(0, Fraction(0)), b.get(0, Fraction(0))
    if x == y:
        return f"Yes, that is right: both sides are {number(x, both=True)}."
    return f"No: {left.strip()} is {number(x, both=True)}, not {number(y, both=True)}."


def _shown(side: str) -> str:
    side = re.sub(r"\^(\d)", lambda m: algebra.power("", int(m[1])) if m[1] != "1" else "", side.strip())
    return re.sub(r"\s*([-+=])\s*", lambda m: f" {m[1]} ", side).replace(" - ", " − ").replace("*", "×").strip()


def _linear(a: Poly, b: Poly, letter: str, left: str, right: str) -> str:
    steps = []
    now = f"{said(a, letter)} = {said(b, letter)}"
    if "(" in left + right:
        steps.append(f"Multiply out the brackets: {now}")
    moved, constant = b.get(1, Fraction(0)), a.get(0, Fraction(0))
    k, c = a.get(1, Fraction(0)) - moved, b.get(0, Fraction(0)) - constant
    if moved and a.get(1):
        steps.append(f"{'Subtract' if moved > 0 else 'Add'} {said({1: abs(moved)}, letter)} {'from' if moved > 0 else 'to'} both sides: "
                     f"{said({1: k, 0: constant}, letter)} = {number(b.get(0, Fraction(0)))}")
    elif moved:
        steps.append(f"Get {letter} on one side: {said({1: -k, 0: b.get(0, Fraction(0))}, letter)} = {number(constant)}")
        k, c = -k, -c
        if b.get(0):
            constant = b[0]
        else:
            constant = Fraction(0)
    if constant:
        steps.append(f"{'Subtract' if constant > 0 else 'Add'} {number(abs(constant))} {'from' if constant > 0 else 'to'} both sides: "
                     f"{said({1: k}, letter)} = {number(c)}")
    if k != 1:
        undo = f"Divide both sides by {number(k)}" if k.denominator == 1 else f"Multiply both sides by {number(1 / k)}"
        steps.append(f"{undo}: {letter} = {number(c / k)}")
    x = c / k
    check = f"Check: the left side is {number(algebra.value_at(a, x))} and the right side is {number(algebra.value_at(b, x))}."
    return _worked(f"**{letter} = {number(x, both=True)}**", steps, check)


def _worked(lead: str, steps: list[str], check: str = "") -> str:
    lines = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
    return "\n\n".join(p for p in (lead, lines, check) if p)


def _root_said(top: Fraction, inside: Fraction, under: Fraction) -> tuple[str, float, float]:
    outside, left = _square_out(inside)
    a, b = top / under, outside / under
    scale = math.lcm(a.denominator, b.denominator)
    lead = number(a * scale) if a else ""
    root = ("" if abs(b * scale) == 1 else number(abs(b * scale))) + f"√{number(left)}"
    text = f"{lead} ± {root}" if lead else f"±{root}"
    text = f"({text})/{scale}" if scale != 1 else text
    size = math.sqrt(inside) / abs(float(under))
    return text, float(a) + size, float(a) - size


def _square_out(value: Fraction) -> tuple[Fraction, Fraction]:
    """(what comes out of the root, what stays): 12 is (2, 3)."""
    inside, out = value.numerator * value.denominator, 1
    for n in range(min(math.isqrt(inside), 3000), 1, -1):
        if inside % (n * n) == 0:
            out, inside = n, inside // (n * n)
            break
    return Fraction(out, value.denominator), Fraction(inside)


def _quadratic(poly: Poly, letter: str, moved: bool) -> str:
    a, b, c = (poly.get(n, Fraction(0)) for n in (2, 1, 0))
    steps = [f"Write it with 0 on one side: {said(poly, letter)} = 0"] if moved else []
    inside = b * b - 4 * a * c
    root = algebra.rational_root(poly)
    if root is not None:
        other = -b / a - root
        roots = sorted({root, other})
        each = " or ".join(f"{letter} = {number(r)}" for r in roots)
        steps += [f"Factorise: {algebra.said_factors(poly, letter)} = 0", f"A product is 0 only when one of its factors is 0, so {each}"]
        lead = " or ".join(f"{letter} = {number(r, both=True)}" for r in roots) + (" (a repeated root)" if len(roots) == 1 else "")
        check = f"Check with {letter} = {number(roots[0])}: {said(poly, letter)} comes to {number(algebra.value_at(poly, roots[0]))}."
        return _worked(f"**{lead}**", steps, check)
    steps += [f"It does not factorise neatly, so use the formula {letter} = (−b ± √(b² − 4ac)) / 2a "
              f"with a = {number(a)}, b = {number(b)}, c = {number(c)}",
              f"b² − 4ac = {number(b * b)} − 4 × {_wrapped(a)} × {_wrapped(c)} = {number(inside)}"]
    if inside < 0:
        exact = re.sub(r"√1(?!\d)", "", _root_said(-b, -inside, 2 * a)[0])
        exact = exact[:-1] + "i)" if exact.endswith(")") else re.sub(r"(\)/\d+)?$", lambda m: "i" + (m[0] or ""), exact, count=1)
        why = "That is negative, and no real number has a negative square, so the graph never crosses the axis"
        return _worked(f"**No real solutions.** With complex numbers, {letter} = {exact}.", [*steps, why])
    exact, high, low = _root_said(-b, inside, 2 * a)
    lead = f"**{letter} = {exact}**, which is about {decimal(high).removeprefix('about ')} or {decimal(low).removeprefix('about ')}"
    return _worked(lead, [*steps, f"Put that in: {letter} = ({number(-b)} ± √{number(inside)}) / {number(2 * a)} = {exact}"])


def _wrapped(value: Fraction) -> str:
    return f"({number(value)})" if value < 0 else number(value)


def _higher(poly: Poly, letter: str) -> str | None:
    front, parts = algebra.factors(poly)
    if len(parts) < 2 or max(max(p) for p in parts) > 2:
        return None
    roots, rest = [], ""
    for part in parts:
        if max(part) == 1:
            roots.append(-part.get(0, Fraction(0)) / part[1])
        else:
            inside = part.get(1, Fraction(0)) ** 2 - 4 * part[2] * part.get(0, Fraction(0))
            if inside < 0:
                rest = f"{said(part, letter)} = 0 has no real roots"
            else:
                rest = f"{said(part, letter)} = 0 gives {letter} = {_root_said(-part.get(1, Fraction(0)), inside, 2 * part[2])[0]}"
    lead = " or ".join(f"{letter} = {number(r, both=True)}" for r in sorted(set(roots)))
    steps = [f"Try small whole numbers that divide the constant: {letter} = {number(roots[0])} makes it 0",
             f"Divide that factor out and factorise the rest: {algebra.said_factors(poly, letter)} = 0", "Set each factor to 0"]
    return _worked(f"**{lead}**" + (f", and {rest}" if rest else ""), steps)


def _pair(first: str, second: str) -> str | None:
    rows = [_row(text) for text in (first, second)]
    if not (letters := _two_letters(rows)):
        return None
    x, y = letters
    (a, b, c), (d, e, f) = [(r.get((x,), Fraction(0)), r.get((y,), Fraction(0)), -r.get((), Fraction(0))) for r in rows]
    under = a * e - b * d
    if under == 0:
        return _no_single_answer(a * f == c * d and b * f == c * e)
    one, two = (c * e - b * f) / under, (a * f - c * d) / under
    return _worked(f"**{x} = {number(one, both=True)}, {y} = {number(two, both=True)}**", _pair_steps((a, b, c), (d, e, f), x, y, one, two),
                   f"Check in the first: {number(a)} × {_wrapped(one)} + {_wrapped(b)} × {_wrapped(two)} = {number(c)}.")


def _row(text: str) -> dict:
    """One equation as left minus right."""
    left, right = text.split("=")
    return algebra._add(algebra.terms(left), algebra.terms(right), -1)


def _two_letters(rows: list[dict]) -> list[str] | None:
    """The two letters of a linear pair, or None when it is not one."""
    letters = sorted({c for row in rows for k in row for c in k})
    if len(letters) != 2 or any(len(k) > 1 for row in rows for k in row):
        return None
    return letters


def _no_single_answer(same: bool) -> str:
    if same:
        return "Both equations are the same line, so every point on it is a solution."
    return "There is no solution: the two lines are parallel and never meet."


def _side(row: tuple, x: str, y: str) -> str:
    left = said({2: row[0], 1: row[1]}, "?").replace("?²", x).replace("?", y)
    return f"{left} = {number(row[2])}"


def _pair_steps(p: tuple, q: tuple, x: str, y: str, one: Fraction, two: Fraction) -> list[str]:
    if not p[1] or not q[1] or not p[0] or not q[0]:
        return ["One equation has a single letter, so it gives that letter straight away", "Put it into the other equation and solve for the second letter"]
    up, down = q[1], p[1]
    scale = Fraction(math.gcd(up.numerator, down.numerator), math.lcm(up.denominator, down.denominator))
    up, down = up / scale, down / scale
    p2, q2 = tuple(v * up for v in p), tuple(v * down for v in q)
    k, c = p2[0] - q2[0], p2[2] - q2[2]
    return [f"Line the equations up: {_side(p, x, y)} and {_side(q, x, y)}", f"Scale them so the {y} terms match: {_side(p2, x, y)} and {_side(q2, x, y)}",
            f"Subtract the second from the first, which removes {y}: {said({1: k}, x)} = {number(c)}, so {x} = {number(one)}",
            f"Put {x} = {number(one)} back into the first equation: {y} = {number(two)}"]


# --- factorise, expand, simplify ---------------------------------------------------

_SHAPED = re.compile(r"\b(?P<act>factori[sz]e|factor|expand|multiply out|simplify)\b\s*:?\s*(?:the\s+)?(?:expression\s+)?(?P<x>.*[a-z²³].*)$", re.I)


def _reshaped(_request: Request, text: str) -> str | None:
    found = _SHAPED.search(text)
    if not found or "=" in found["x"]:
        return None
    body = _FOR.sub("", found["x"].rstrip("?.! "))
    poly, letter = polynomial(body)
    if not set(poly) - {0}:
        return None
    act = found["act"].lower()
    if not act.startswith("factor"):
        return f"**{said(poly, letter)}**\n\nMultiply each term inside a bracket by what is outside it, then add the terms with the same power of {letter}."
    front, parts = algebra.factors(poly)
    if len(parts) + (front != 1) < 2:
        return f"**{said(poly, letter)}** does not factorise with whole numbers."
    made = f"**{algebra.said_factors(poly, letter)}**"
    if set(poly) <= {0, 1, 2} and poly.get(2) == 1 and poly.get(0) and all(max(p) == 1 for p in parts):
        p, q = sorted((part.get(0, Fraction(0)) for part in parts), key=abs)
        return (f"{made}\n\nLook for two numbers that multiply to {number(poly[0])} and add to {number(poly.get(1, Fraction(0)))}: "
                f"{number(p)} and {number(q)}. They go into the brackets.")
    return f"{made}\n\nMultiply the factors back out to check: you get {said(poly, letter)}."


# --- calculus ----------------------------------------------------------------------

_CALC = re.compile(
    r"(?:\b(?P<diff>differentiate|differentiating|derivative of|d/dx(?: of)?|gradient function of)"
    r"|\b(?P<int>integrate|integrating|integral of|antiderivative of|∫)|(?P<int2>∫))\s*:?\s*(?P<x>.+)$", re.I)
_LIMITS = re.compile(r"\s+(?:from|between)\s+(-?\d{1,6}(?:\.\d{1,4})?)\s+(?:to|and)\s+(-?\d{1,6}(?:\.\d{1,4})?)$", re.I)
_FUNCTION = re.compile(r"^(?P<k>-?\d{0,6})\*?(?P<f>sin|cos|tan|ln|log|exp|sqrt|e\*\*)\(?(?P<in>-?\d{0,4})\*?(?P<x>[a-z])\)?$")
#: f -> (its derivative with u inside, its integral with u inside); {u} is the inside.
_TABLE = {"sin": ("cos({u})", "−cos({u})"), "cos": ("−sin({u})", "sin({u})"), "tan": ("sec²({u})", "−ln|cos({u})|"), "ln": ("1/{u}", ""),
          "exp": ("e^({u})", "e^({u})"),
          "e**": ("e^({u})", "e^({u})"), "sqrt": ("1/(2√({u}))", "⅔({u})√({u})"), "log": ("1/({u} ln 10)", "")}


def _split_terms(text: str) -> list[str]:
    """A sum cut at its outer + and −, each with its sign."""
    out, depth, start = [], 0, 0
    for i, c in enumerate(text):
        depth += (c == "(") - (c == ")")
        if depth == 0 and c in "+-" and i > start and text[i - 1] not in "*/(":
            out.append(text[start:i])
            start = i
    return [t.lstrip("+") for t in [*out, text[start:]] if t.strip("+")]


def _term_of(term: str, integral: bool) -> tuple[str, str]:
    """(the term's derivative or integral, the rule used)."""
    if found := _FUNCTION.match(term):
        k = Fraction({"": 1, "-": -1}.get(found["k"], found["k"]))
        inside = Fraction({"": 1, "-": -1}.get(found["in"], found["in"]))
        rule = _TABLE[found["f"]][integral]
        if not rule or not inside:
            raise NotAlgebra("rule")
        made = rule.replace("{u}", said({1: inside}, found["x"]))
        factor = k / inside if integral else k * inside
        if found["f"] in ("ln", "log"):
            factor, made = Fraction(1), rule.replace("{u}", found["x"]).replace("1/", f"{number(k)}/" if k > 0 else f"−{number(-k)}/", 1)
        if made.startswith("−"):
            factor, made = -factor, made[1:]
        shown = {1: "", -1: "−"}.get(factor, f"({number(factor)})" if factor.denominator != 1 else number(factor).replace("-", "−"))
        return shown + made, "chain" if inside != 1 else "table"
    poly, letter = polynomial(term.replace("**", "^"))
    made = {n + 1: v / (n + 1) for n, v in poly.items()} if integral else {n - 1: v * n for n, v in poly.items() if n}
    return said(made, letter), "power"


def _calculus(_request: Request, text: str) -> str | None:
    found = _CALC.search(text)
    if not found:
        return None
    integral = not found["diff"]
    body, limits = _calc_body(found["x"], integral)
    done = [_term_of(_loosened(t), integral) for t in _raw_terms(body)]
    joined = _summed([made for made, _rule in done])
    if limits:
        return _definite(body, joined, limits)
    why = _rules_said({r for _m, r in done}, integral)
    lead = f"**{joined} + C**" if integral else f"**{joined}**"
    return _worked(lead, why, "C is any constant: its derivative is 0, so the answer is not complete without it." if integral else "")


def _calc_body(asked: str, integral: bool) -> tuple[str, re.Match | None]:
    """(the expression alone, the limits of a definite integral if it has them)."""
    body = _FOR.sub("", asked.rstrip("?.! "))
    limits = _LIMITS.search(body) if integral else None
    body = re.sub(r"\s*\bd[a-z]$|\s+with respect to [a-z]$", "", _LIMITS.sub("", body)).strip()
    body = re.sub(r"^(?:y|f\(x\))\s*=\s*", "", body)
    return re.sub(rf"\b({algebra._NAMES})\s*(-?\d{{0,4}}[a-z])\b", r"\1(\2)", body, flags=re.I), limits


def _raw_terms(body: str) -> list[str]:
    """The signed terms of the expression, with e^x written as exp(x)."""
    cleaned = algebra.plain(re.sub(r"\be\s*\^", "exp", body)) if "exp" in body else body.replace(" ", "")
    return _split_terms(re.sub(r"\be\^\(?(-?\d{0,4}[a-z])\)?", r"exp(\1)", cleaned))


def _summed(terms: list[str]) -> str:
    """The worked terms put back into one sum, leaving out the zeros."""
    joined = ""
    for made in terms:
        if made != "0":
            joined += (f" − {made[1:]}" if made.startswith("−") else f" + {made}") if joined else made
    return joined or "0"


def _rules_said(rules: set[str], integral: bool) -> list[str]:
    power = ("Integrate each term by itself: raise the power by 1, then divide by the new power" if integral
             else "Differentiate each term by itself: multiply by the power, then take 1 off the power; a constant goes to 0")
    why = [power] if "power" in rules else []
    why += ["Use the standard results for the functions"] if rules - {"power"} else []
    why += [("Divide" if integral else "Multiply") + " by the number in front of x inside the function"] if "chain" in rules else []
    return why


def _definite(body: str, joined: str, limits: re.Match) -> str:
    poly, _letter = polynomial(body)
    whole = {n + 1: v / (n + 1) for n, v in poly.items()}
    low, high = Fraction(limits[1]), Fraction(limits[2])
    total = algebra.value_at(whole, high) - algebra.value_at(whole, low)
    steps = [f"Integrate: {joined}", f"Put in {number(high)}: {number(algebra.value_at(whole, high))}",
             f"Put in {number(low)}: {number(algebra.value_at(whole, low))}", "Subtract the second from the first"]
    return _worked(f"**{number(total, both=True)}**", steps)


def _loosened(term: str) -> str:
    """A term as `_FUNCTION` reads it: "3sin(2x)" as "3*sin(2*x)"."""
    try:
        return algebra.plain(re.sub(rf"(\d)(?={algebra._NAMES})", r"\1*", term)).replace("e**(", "exp(")
    except NotAlgebra:
        return term


# --- practice on a subject the notes do not hold ----------------------------------------------


def practice(topic: str, count: int = 0, seed: str = "") -> str | None:
    """Questions with their answers underneath, from what is built in: capitals, sums, or a written explanation with words left out."""
    low = composer_known.plain(re.sub(r"\b(?:some|a few|my|the|basic|simple|easy)\b", "", topic.lower())).strip()
    rng = random.Random(f"{seed}|{low}")
    count = max(1, min(count or 5, 12))
    asked = _capitals(low, rng, count) or _sums(low, rng, count) or _gaps(low, count) or _from_entry(low, count)
    if not asked:
        return None
    rows = "\n".join(f"{i}. {q}" for i, (q, _a) in enumerate(asked, 1))
    held = "\n".join(f"{i}. {a}" for i, (_q, a) in enumerate(asked, 1))
    return f"{rows}\n\n**Answers, for when you have tried:**\n\n{held}"


def _capitals(low: str, rng: random.Random, count: int) -> list[tuple[str, str]]:
    if not re.search(r"\bcapitals?\b|\bcountries\b|^geography$", low):
        return []
    held = {name: row for name, row in reference.countries().items() if len(row.get("capital", [])) == 1 and row.get("population", 0) > 4_000_000}
    near = {name: row for name, row in held.items() if any(c.lower() in low for c in row["continent"])} or held
    return [(f"What is the capital of {name}?", near[name]["capital"][0]) for name in rng.sample(sorted(near), min(count, len(near)))]


def _sums(low: str, rng: random.Random, count: int) -> list[tuple[str, str]]:
    maker = next((m for pattern, m in _MAKERS if re.search(pattern, low)), None)
    return [maker(rng) for _ in range(count)] if maker else []


def _fraction_sum(rng: random.Random) -> tuple[str, str]:
    a, b = (Fraction(rng.choice((1, 2, 3, 5)), rng.choice((4, 7, 8, 9))) for _ in range(2))
    sign = rng.choice("+×÷") if a <= b else rng.choice("+-×÷")
    return f"{a} {sign} {b}", str({"+": a + b, "-": a - b, "×": a * b, "÷": a / b}[sign])


def _percent_sum(rng: random.Random) -> tuple[str, str]:
    rate, of = rng.choice((5, 10, 15, 20, 25, 30, 40, 60, 75)), rng.randint(2, 40) * 20
    return f"What is {rate}% of {of}?", f"{rate * of / 100:g}"


def _equation(rng: random.Random) -> tuple[str, str]:
    x, a, b = rng.randint(2, 12), rng.randint(2, 9), rng.randint(1, 20)
    return f"Solve {a}x + {b} = {a * x + b}", f"x = {x}"


def _whole_sum(sign: str):  # noqa: ANN202
    def make(rng: random.Random) -> tuple[str, str]:
        a, b = (rng.randint(2, 12), rng.randint(2, 12)) if sign in "×÷" else (rng.randint(20, 99), rng.randint(11, 60))
        a, b = max(a, b), min(a, b)
        return (f"{a * b} ÷ {b}", str(a)) if sign == "÷" else (f"{a} {sign} {b}", str({"+": a + b, "-": a - b, "×": a * b}[sign]))
    return make


_MAKERS = (
    (r"\bfractions?\b", _fraction_sum), (r"\bpercent", _percent_sum), (r"\bequations?\b|\balgebra\b", _equation),
    (r"\bmultipl|\btimes? tables?\b", _whole_sum("×")), (r"\bdivi(?:sion|ding)\b", _whole_sum("÷")), (r"\bsubtract", _whole_sum("-")), (r"\badd(?:ition|ing)\b|\bmental maths?\b|^(?:arithmetic|sums|maths?)$", _whole_sum("+")),
)


def _gaps(low: str, count: int) -> list[tuple[str, str]]:
    """The sentences of a written explanation, each with its most telling word left out."""
    card = composer_known.find("explain", low) or composer_known.find("explain", f"what is {low}")
    text = re.sub(r"```.*?```|[*_`#]", "", card["answer"], flags=re.S) if card else ""
    asked: list[tuple[str, str]] = []
    for line in re.split(r"(?<=[.!?])\s+|\n+", text):
        words = [w for w in re.findall(r"[a-z]{5,}", line) if w[:5] not in low and w not in _EVERYDAY]
        if 6 < len(line.split()) < 32 and line[-1] in ".!?" and words:
            gone = max(words, key=len)
            asked.append((re.sub(rf"\b{gone}\b", "_____", line, count=1).replace("_____", "\\_\\_\\_\\_"), gone))
    return asked[:count]


def _from_entry(low: str, count: int) -> list[tuple[str, str]]:
    """What the built-in encyclopedia says of it, as questions."""
    entry = reference.article(low)
    return [(q.replace("_____", "\\_\\_\\_\\_"), a) for q, a in composer_ideas.cards_from(entry.title, entry.text)[:count]] if entry else []


_EVERYDAY = frozenset("about after again because before being could every there these thing things those through usually which while would other their where known called together different something without between".split())
