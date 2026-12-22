"""An overview of many notes as an account, not a run of "You wrote “...”" lines (audit b1, 2026-12-22).

"What do I know about Portugal?" over thirteen notes was the count, a line naming two of them, then thirteen
paragraphs, ten of them opening "You wrote". Past the lines an overview shows, what people ask a subject for is told
first (when, what is booked, what it costs, what is still open), one line of each before a second of any, as one list
under the count; the rest of the notes keep their order behind Show more. The words are the notes' own: this orders and
trims lines the digest already told, it writes none."""

from __future__ import annotations

import re
from collections.abc import Callable

from tessellate.ai import recognise
from tessellate.core.lazyre import lazy_compile

#: What a line answers, most asked first. The day is read by the recogniser (the caller's `dated`).
_BOOKED = lazy_compile(r"\b(?:booked|reserved|bought|paid|confirmed|ordered)\b", re.I)
#: An amount is read by the recogniser (`says_shape`); these name one beside a bare figure ("apartment budget 940").
_COST = lazy_compile(r"\b(?:budget|costs?|price|fare|rent|total)\b[^.]*\d", re.I)
_OPEN = lazy_compile(r"\bstill (?:has|to do|open|need|needs)\b|\bnot yet\b", re.I)
#: "You wrote “X”": the app's words before the note's own.
_WROTE = lazy_compile(r"^You (?:wrote|noted|noted down|put down|wrote down) (?P<said>“[^”]+”)(?P<end>\.?)$")
#: "You noted Flights: booked, seats 14A and 14B, and TP1351": a label and its line, joined up again by the app.
_NOTED = lazy_compile(r"^You noted (?=[^“”:]{2,40}: )")
#: A run of quoted lines this long reads as a dump of the notes.
RUN = 3


def reads_as_a_run(lines: list[str]) -> bool:
    return sum(1 for line in lines if _WROTE.match(line) or _NOTED.match(line)) >= RUN


def only_quotes(clauses: list[str]) -> bool:
    """Whether most of what a story would tell is the notes quoted: "In November, you wrote “...”. Soon after, you
    wrote “...”" tells no course of events, so the notes are listed."""
    quoted = sum(1 for clause in clauses if "you wrote “" in clause)
    return quoted >= RUN and quoted * 2 >= len(clauses)


def _asked_first(lines: list[str], dated: Callable[[str], bool]) -> list[str]:
    """The first line of each thing asked for, in that order, then the others as they were."""
    tests = (dated, _BOOKED.search, lambda line: _COST.search(line) or recognise.says_shape("money", line), _OPEN.search)
    lead: list[str] = []
    for test in tests:
        found = next((line for line in lines if line not in lead and test(line)), None)
        if found:
            lead.append(found)
    return lead + [line for line in lines if line not in lead]


def _bullet(line: str, rows: list[dict]) -> str:
    """`line` as an item of the list: the quote alone, its row pointing at it. A line the app joined up is quoted from
    the note it came from."""
    row = next((r for r in rows if r.get("sentence") and str(r["sentence"]).rstrip(".") in line), None)
    quoted = _WROTE.match(line)
    said = quoted["said"] if quoted else ""
    if not said and _NOTED.match(line) and row and "\n" not in str(row.get("source") or "\n"):
        said = f"“{str(row['source']).strip().rstrip('.')}”"
    if not said:
        return f"- {line}"
    if row:
        row["sentence"] = said
    return f"- {said}."


def told(lines: list[str], rows: list[dict], dated: Callable[[str], bool]) -> list[str]:
    """The told lines of an overview, in the order an account wants them, as one list. When one of them is
    already a list or a table, nothing is changed."""
    if not reads_as_a_run(lines) or any("\n" in line or line.startswith(("- ", "|")) for line in lines):
        return lines
    return [_bullet(line, rows) for line in _asked_first(lines, dated)]


def joined(paragraphs: list[str]) -> str:
    """The answer's paragraphs, a list's items one under the other rather than a blank line apart."""
    text = ""
    for at, part in enumerate(paragraphs):
        tight = at and part.startswith("- ") and paragraphs[at - 1].startswith("- ")
        text += ("" if not at else "\n" if tight else "\n\n") + part
    return text
