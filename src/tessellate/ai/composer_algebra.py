"""Exact school algebra: polynomials in one letter and linear equations in two, over fractions (L-chat-8402).

A question is untrusted text, so nothing is evaluated: Python's `ast` parses it and only numbers, + - * / ^, brackets
and single letters are walked. Powers stop at `MAX_DEGREE` and the text at `MAX_CHARS`, so no input holds a request.
"""

from __future__ import annotations

import ast
import math
import re
from fractions import Fraction

MAX_CHARS, MAX_DEGREE, MAX_DIGITS = 160, 8, 12
Poly = dict[int, Fraction]

_SUP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")
_FROM_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_NAMES = r"(?:sin|cos|tan|ln|log|exp|sqrt)"


class NotAlgebra(ValueError):
    """The text is no expression this module reads."""


def plain(text: str) -> str:
    """"x² + 5x × 2" as "x**2 + 5*x * 2": the marks people type, as the parser wants them."""
    said = str(text or "").lower().strip().rstrip("?.!, ")
    if len(said) > MAX_CHARS:
        raise NotAlgebra("too long")
    said = re.sub(r"([⁰¹²³⁴⁵⁶⁷⁸⁹]{1,3})", lambda m: "^" + m[1].translate(_FROM_SUP), said)
    for typed, sign in (("squared", "^2"), ("cubed", "^3"), ("to the power of", "^"), ("plus", "+"), ("minus", "-"), ("times", "*"), ("divided by", "/"), ("equals", "="),
                        ("−", "-"), ("–", "-"), ("×", "*"), ("÷", "/"), ("·", "*"), ("**", "^")):
        said = said.replace(typed, sign)
    said = re.sub(r"(?<=\d) x (?=\d)", "*", said)
    said = re.sub(r"\s+", "", said)
    said = re.sub(r"(\d|\))(?=[a-z(])", r"\1*", said)
    said = re.sub(r"(?<![a-z])([a-z])(?=\()", r"\1*", said)
    said = re.sub(r"\)(?=\d)", ")*", said)
    if re.search(r"\d{%d}" % (MAX_DIGITS + 1), said):
        raise NotAlgebra("too large")
    return said.replace("^", "**")


def _mul(a: dict, b: dict) -> dict:
    out: dict = {}
    for ka, va in a.items():
        for kb, vb in b.items():
            key = tuple(sorted(ka + kb))
            if len(key) > MAX_DEGREE:
                raise NotAlgebra("degree")
            out[key] = out.get(key, Fraction(0)) + va * vb
    return out


def _add(a: dict, b: dict, sign: int = 1) -> dict:
    out = dict(a)
    for k, v in b.items():
        out[k] = out.get(k, Fraction(0)) + sign * v
    return out


def _power(base: dict, by: dict) -> dict:
    if set(by) - {()}:
        raise NotAlgebra("power")
    n = by.get((), Fraction(0))
    if n.denominator != 1 or not 0 <= n <= MAX_DEGREE:
        raise NotAlgebra("power")
    out = {(): Fraction(1)}
    for _ in range(int(n)):
        out = _mul(out, base)
    return out


def _walk(node: ast.AST) -> dict:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return {(): Fraction(str(node.value))}
    if isinstance(node, ast.Name) and len(node.id) == 1:
        return {(node.id,): Fraction(1)}
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return _add({}, _walk(node.operand), -1 if isinstance(node.op, ast.USub) else 1)
    if isinstance(node, ast.BinOp):
        return _joined(node.op, _walk(node.left), _walk(node.right))
    raise NotAlgebra("form")


def _joined(op: ast.operator, a: dict, b: dict) -> dict:
    if isinstance(op, (ast.Add, ast.Sub)):
        return _add(a, b, 1 if isinstance(op, ast.Add) else -1)
    if isinstance(op, ast.Mult):
        return _mul(a, b)
    if isinstance(op, ast.Pow):
        return _power(a, b)
    if isinstance(op, ast.Div) and not set(b) - {()} and b.get(()):
        return {k: v / b[()] for k, v in a.items()}
    raise NotAlgebra("division")


def terms(text: str) -> dict:
    """The expression as {letters: coefficient}, ("x", "x") for x²."""
    try:
        tree = ast.parse(plain(text), mode="eval")
        return {k: v for k, v in _walk(tree.body).items() if v}
    except (SyntaxError, RecursionError, MemoryError, OverflowError, ZeroDivisionError, ValueError) as error:
        raise NotAlgebra(str(error)) from error


def polynomial(text: str) -> tuple[Poly, str]:
    """(the coefficients by power, the letter) of an expression in one letter at most."""
    found = terms(text)
    letters = {c for k in found for c in k}
    if len(letters) > 1:
        raise NotAlgebra("letters")
    return {len(k): v for k, v in found.items()}, next(iter(letters), "x")


def number(value: Fraction, *, both: bool = False) -> str:
    """"7", "5/2", or with `both` "5/2 (2.5)"."""
    value = Fraction(value)
    if value < 0:
        return "−" + number(-value, both=both).replace("(", "(−")
    if value.denominator == 1:
        return f"{value.numerator:,}" if abs(value.numerator) >= 10000 else str(value.numerator)
    said = f"{value.numerator}/{value.denominator}"
    return f"{said} ({decimal(value)})" if both else said


def decimal(value: float | Fraction, places: int = 4) -> str:
    """A number to `places` at most, "about" said when it was cut."""
    said = f"{round(float(value), places):,.{places}f}".rstrip("0").rstrip(".")
    return said if abs(float(value) - round(float(value), places)) < 1e-12 else f"about {said}"


def power(letter: str, n: int) -> str:
    return "" if n == 0 else letter if n == 1 else letter + str(n).translate(_SUP)


def said(poly: Poly, letter: str = "x") -> str:
    """"x² − 5x + 6"."""
    out = ""
    for n in sorted((k for k, v in poly.items() if v), reverse=True):
        value, size = poly[n], abs(poly[n])
        shown = "" if size == 1 and n else number(size)
        if n and "/" in shown:
            shown = f"({shown})"
        out += (" − " if value < 0 else " + ") if out else ("−" if value < 0 else "")
        out += shown + power(letter, n)
    return out or "0"


def value_at(poly: Poly, x: Fraction) -> Fraction:
    return sum((v * x**n for n, v in poly.items()), Fraction(0))


def rational_root(poly: Poly) -> Fraction | None:
    """A root that is a fraction, by the rational root rule; None when there is none or the numbers are large."""
    if not poly.get(0):
        return Fraction(0)
    scale = math.lcm(*(v.denominator for v in poly.values()))
    first, last = abs(int(poly[max(poly)] * scale)), abs(int(poly[0] * scale))
    if first > 5000 or last > 5000:
        return None
    tops = [d for d in range(1, last + 1) if last % d == 0]
    unders = [d for d in range(1, first + 1) if first % d == 0]
    tried = sorted({Fraction(p, q) for p in tops for q in unders})
    return next((r for t in tried for r in (t, -t) if value_at(poly, r) == 0), None)


def without_root(poly: Poly, root: Fraction) -> Poly:
    """`poly` divided by (x − root), which divides it."""
    out, carried = {}, Fraction(0)
    for n in range(max(poly), 0, -1):
        carried = poly.get(n, Fraction(0)) + carried * root
        out[n - 1] = carried
    return {k: v for k, v in out.items() if v}


def factors(poly: Poly) -> tuple[Fraction, list[Poly]]:
    """(a number in front, the factors), as far as whole and fractional roots go."""
    rest, found = dict(poly), []
    while rest and max(rest) > 0 and (max(rest) > 1) and (root := rational_root(rest)) is not None:
        rest = without_root(rest, root)
        found.append({1: Fraction(root.denominator), 0: Fraction(-root.numerator)})
        rest = {k: v / root.denominator for k, v in rest.items()}
    if rest and max(rest) > 0:
        front = Fraction(math.gcd(*(v.numerator for v in rest.values())), math.lcm(*(v.denominator for v in rest.values())))
        front = -front if rest[max(rest)] < 0 else front
        found.append({k: v / front for k, v in rest.items()})
        return front, found
    return rest.get(0, Fraction(1)), found


def said_factors(poly: Poly, letter: str) -> str:
    front, parts = factors(poly)
    lead = "" if front == 1 else "−" if front == -1 else number(front)
    shown: dict[str, int] = {}
    for part in sorted(parts, key=lambda p: (len(p) > 1, max(p), -float(p.get(0, 0)))):
        text = said(part, letter)
        text = text if len(part) == 1 and max(part) == 1 and part[1] == 1 else f"({text})"
        shown[text] = shown.get(text, 0) + 1
    return lead + "".join(t if n == 1 else t + str(n).translate(_SUP) for t, n in shown.items())
