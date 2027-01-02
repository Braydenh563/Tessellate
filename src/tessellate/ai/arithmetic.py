"""Plain arithmetic for the composer: "what is 12 * (3 + 4)?".

Our own, in place of the vendored simpleeval the Gemini branch brought in
(2026-10-10 triage, decision 1): a question is untrusted text, so the grammar
is the smallest that answers it. Numbers, + - * / ** %, parentheses and a
leading minus; anything else (a name, a call, an attribute, a comparison) is
refused by the parser, never evaluated. Python's `ast` does the parsing, so
there is no hand-written tokeniser to get wrong; only the node types below
are walked.

Bounded as well as narrow: `2 ** 99999999` is valid arithmetic and would hold
the request thread for minutes, so an exponent over `MAX_EXPONENT` or an
answer over `MAX_MAGNITUDE` is refused rather than computed.
"""

from __future__ import annotations

import ast
from decimal import Decimal
import operator
import re

from tessellate.ai import recognise
from tessellate.core.lazyre import lazy_compile

MAX_EXPONENT = 100
MAX_MAGNITUDE = 1e15
MAX_CHARS = 80

_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

#: What a question may hold around the sum: "what is", "calculate", a "?".
#: "x" and "×" are read as times, "÷" as divided by, "^" as a power.
#: The trailing "?", "=" and "." come off in `sum_in`: a lazy `.+?` before
#: `\s*[?=.]*\s*$` was quadratic on a run of whitespace (CodeQL).
_ASK = lazy_compile(r"^\s*(?:what(?:'?s| is)|calculate|compute|work out)\s+(?P<expr>\S.*)$", re.I)
_ALLOWED = lazy_compile(r"^[\d\s.+\-*/%()^x×÷]+$")
#: "1,000" is a thousand: a comma between a digit and three more is grouping (L-chat-22).
_GROUPED = lazy_compile(r"(?<=\d),(?=\d{3}(?!\d))")


#: "1 000" is a thousand too (L-chat-2220), and "3.5e3" is 3,500: both are read before the grammar check.
_SPACED = lazy_compile(r"(?<=\d) (?=\d{3}(?!\d))")
_EXPONENT = lazy_compile(r"(?<![\w.])(\d+(?:\.\d+)?)e([+-]?\d{1,2})(?![\w.])", re.I)


class NotArithmetic(ValueError):
    """The text is not a sum this module will work out. `refused` is true when it
    is a sum we will not do (zero divisor, too large), so the answer can say so."""

    def __init__(self, message: str = "", *, refused: bool = False):
        super().__init__(message)
        self.refused = refused


def _walk(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _walk(node.body)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = _walk(node.operand)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        left, right = _walk(node.left), _walk(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise NotArithmetic("exponent too large", refused=True)
        try:
            value = _BINARY[type(node.op)](left, right)
        except (ZeroDivisionError, OverflowError) as exc:
            raise NotArithmetic(str(exc), refused=True) from exc
        if isinstance(value, complex) or abs(value) > MAX_MAGNITUDE:
            raise NotArithmetic("answer out of range", refused=True)
        return value
    raise NotArithmetic(f"{type(node).__name__} is not arithmetic")


def evaluate(expression: str) -> float:
    """The value of `expression`, or `NotArithmetic`."""
    text = _SPACED.sub("", _GROUPED.sub("", (expression or "").strip()))
    text = _EXPONENT.sub(lambda m: format(Decimal(m.group(0)), "f") if abs(int(m.group(2))) <= 15 else m.group(0), text)
    if not text or len(text) > MAX_CHARS or not _ALLOWED.match(text):
        raise NotArithmetic("not a sum")
    text = text.replace("×", "*").replace("x", "*").replace("÷", "/").replace("^", "**")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise NotArithmetic("not a sum") from exc
    if not any(isinstance(node, ast.BinOp) for node in ast.walk(tree)):
        raise NotArithmetic("a number on its own is not a sum")
    return _walk(tree)


#: A sum typed bare ("5 + 5", INBOX 801: it got "None of my tools fits
#: that") needs an operator no date or code uses: `+ * x × ÷ ^ %`, or a minus
#: or a slash with a space on each side. "2024-10-11" and "10/11" are dates.
_BARE_OPERATOR = lazy_compile(r"[+*x×÷^%]|\s[-/]\s")
#: "100/7" or "2.5/4": an unspaced slash is a sum only when it cannot be a day ("3/11"
#: stays a date): a decimal, or a first number past 31 (Utilities row 1, the 40-phrase set).
_BARE_DIVIDE = lazy_compile(r"^\s*(?:\d*\.\d+|\d{3,}|3[2-9]|[4-9]\d)\s*/\s*\d+(?:\.\d+)?\s*$|^\s*\d+\s*/\s*\d*\.\d+\s*$")


def sum_in(question: str, *, refused: bool = False) -> str | None:
    """The sum a question asks for ("what is 2 + 2?" gives "2 + 2", and "5 + 5"
    on its own gives "5 + 5"), or None when the question is not only a sum.
    With `refused`, a sum we will not do (1/0, 2^1000000) is returned too, for `refusal`."""
    match = _ASK.match(question or "")
    if match:
        expr = match.group("expr")
    elif _BARE_OPERATOR.search(question or "") or _BARE_DIVIDE.match(question or ""):
        expr = (question or "").strip()
    else:
        return None
    expr = expr.rstrip(" \t?=.")
    try:
        evaluate(expr)
    except NotArithmetic as exc:
        return expr if refused and exc.refused else None
    return expr


def refusal(expression: str) -> str | None:
    """The `utility_sum_refused_*` phrase for a sum that is valid but refused, else None."""
    try:
        evaluate(expression)
    except NotArithmetic as exc:
        if not exc.refused:
            return None
        if "division" in str(exc) or "modulo" in str(exc):
            return "zero"
        return "large"
    return None


def spoken(value: float) -> str:
    """12.0 as "12", 0.1 + 0.2 as "0.3", a long fraction to six places."""
    if float(value).is_integer():
        return f"{int(value):,}"
    return f"{round(value, 6):,}".rstrip("0").rstrip(".")


_COUNT = re.compile(r"\b(\d{1,4})\s*[x×@]\s*$", re.I)


def times(text: str, at: int, each: float) -> tuple[int, float, int] | None:
    """(how many, the whole price, where the count starts) of the price at `at` written as a count and a unit price ("2 x £45")."""
    found = _COUNT.search(text[:at])
    return (int(found[1]), int(found[1]) * each, found.start()) if found and isinstance(each, (int, float)) else None


#: "How much is my trip budget in total?" over "120 pounds for petrol, 80 pounds for food": a real 1.5B read both figures
#: out and never added them (2026-12-26). The sum is the app's to do.
_ASKS_TOTAL = re.compile(r"\b(?:total|altogether|all together|all told|add(?:s|ed)? up|sum of)\b", re.I)
#: The note has its own total, or figures that are parts of one another: adding them would be wrong.
_NOT_A_LIST = re.compile(r"\b(?:total|altogether|in all|left|remaining|instead|was|from|of (?:the|which)|or|options?|quot\w*|s(?:ell|old)|earn\w*|income|salary|wages?|refund\w*|deposits?|balance|ow(?:e|es|ed|ing)|due|discount\w*|goal|target|limit|up to|per|each|a (?:day|night|week|month|year))\b|\d ?[x×]|[x×] ?[$£€¥\d]", re.I)

#: A budget or a price beside what was spent of it: one is part of the other.
_PLANNED = re.compile(r"\b(?:budget\w*|costs?|pric\w+)\b", re.I)
_DONE = re.compile(r"\b(?:spent|paid|bought)\b", re.I)


def _wants_a_total(question: str, content: str) -> bool:
    return bool(_ASKS_TOTAL.search(question)) and not _NOT_A_LIST.search(content) and not (_PLANNED.search(content) and _DONE.search(content))


def _amounts(question: str, content: str) -> list[tuple[float, str]]:
    """(amount, unit) of each sum in the note, the unit as the note says it: "pounds" or "£"."""
    worded = recognise.worded_money(content, question)
    if worded:
        return [(value, content[start:end].split()[-1].lower()) for _sign, value, start, end in worded]
    return [(value, unit) for dimension, value, unit, *_ in recognise.measures(content) if dimension == "money"]


def of_list(question: str, content: str) -> tuple[str, float] | None:
    """`(unit, sum)` of a plain list of amounts when a total is asked for, else None."""
    if not _wants_a_total(question or "", content or ""):
        return None
    found = _amounts(question, content)
    if len(found) < 2 or len({unit for _value, unit in found}) != 1:
        return None
    return found[0][1], sum(value for value, _unit in found)


def total_hint(question: str, content: str) -> str:
    """" (its amounts add up to 200 pounds)", or "" when no total is asked for or the note is no plain list of amounts."""
    found = of_list(question, content)
    return f" (its amounts add up to {in_its_unit(*found)})" if found else ""


def in_its_unit(unit: str, total: float) -> str:
    """A sum in the note's own unit: "£200", "200 pounds"."""
    said = f"{total:,.0f}" if total == int(total) else f"{total:,.2f}"
    return f"{said} {unit}" if unit.isalpha() else f"{unit}{said}"
