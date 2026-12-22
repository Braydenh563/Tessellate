"""Source text: a rule or list the app holds in one place is not written out a second time.

Each check names the place a reader imports from. Two copies drift: before this
file, the month names were typed in forty modules and the picture file types in
twenty, and the picture ones no longer agreed.
"""

from __future__ import annotations

import ast
import functools
import re
from pathlib import Path

from tessellate.core.calendar_words import MONTHS, WEEKDAYS

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "tessellate"

#: The names one after another, however they are held apart: a table, an alternation, a list in a sentence.
_SEP = r"[|,)(?:]+"
CALENDAR = re.compile(_SEP.join(MONTHS) + "|" + _SEP.join(WEEKDAYS), re.I)


@functools.cache
def _trees() -> dict[str, ast.Module]:
    return {p.relative_to(SRC).as_posix(): ast.parse(p.read_text(encoding="utf-8")) for p in sorted(SRC.rglob("*.py"))}


def _strings(node: ast.AST) -> str:
    """The text one literal holds: a string, or a list, set or map of them."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else ""
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return ",".join(_strings(item) for item in node.elts)
    if isinstance(node, ast.Dict):
        return ",".join(_strings(item) for item in (*node.keys, *node.values) if item is not None)
    return ""


def _literals(source: str):
    """(module, line, text) of every literal in `src`, but the ones in `source`."""
    for name, tree in _trees().items():
        if name == source:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.Constant, ast.List, ast.Tuple, ast.Set, ast.Dict)):
                text = _strings(node)
                if text:
                    yield name, node.lineno, text


def test_the_month_and_weekday_names_are_written_once():
    again = sorted({f"{name}:{line}" for name, line, text in _literals("core/calendar_words.py") if CALENDAR.search(text)})
    assert not again, f"take the names from core/calendar_words.py: {again}"


def test_no_module_says_a_day_or_a_month_its_own_way():
    """`calendar`'s names follow the machine's locale; "8 December, and the year when it is not this one" is `day_said`."""
    local = re.compile(r"\bcalendar\.(?:month|day)_(?:name|abbr)\b")
    year = re.compile(r"(?:MONTHS\[|%B).*\.year (?:==|!=)|\.year (?:==|!=).*(?:MONTHS\[|%B)")
    found = [
        f"{name}:{n}"
        for name in _trees() if name != "core/calendar_words.py"
        for n, line in enumerate((SRC / name).read_text(encoding="utf-8").splitlines(), 1)
        if local.search(line) or year.search(line)
    ]
    assert not found, f"use day_said or month_said of core/calendar_words.py: {found}"
