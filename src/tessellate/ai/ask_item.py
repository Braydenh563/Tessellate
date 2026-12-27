"""A thing asked about that is one line of a list: "tell me about The Second Sleep", a book on the reading list.

The list's line said nothing but its own name, so the answer left it out and gave the other items of its list
(L-general-3061), and "the second one" after a list was told the answer used one note. The line, its list and its place
are the answer; a thing another note tells of is that note's, and an nth item then says so."""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import datetime
from typing import NamedTuple

from sqlalchemy.orm import Session

from tessellate.ai import ask_claim, ask_focus, quote_marks, realise
from tessellate.core.calendar_words import PLACES_IN_LIST
from tessellate.core.request_words import ASK_LEAD

_ABOUT = re.compile(rf"{ASK_LEAD}(?:tell me (?:more )?about|what do (?:i know|my notes say) about|what (?:is|was|are|were|about)|what['’]s)\s+(?P<thing>.+?)[?.!\s]*$", re.I)
_NTH = re.compile(
    rf"{ASK_LEAD}(?:(?:and|so) )?(?:(?:tell me (?:more )?about|(?:what|how) about|what(?:['’]s| is| was)|show me)\s+)?the (?P<n>\w+)(?: (?:one|item|thing|book|film|step))?[?.!\s]*$", re.I)
_LINE = re.compile(r"^[^\S\n]*(?:[-*+]|\d{1,3}[.)])\s+(?:\[(?P<box>[ xX])\]\s+)?(?P<item>\S.*?)\s*$", re.M)


class Item(NamedTuple):
    text: str
    at: int
    of: list[str]
    note_id: int
    content: str
    box: str


def _flat(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def _key(text: str) -> str:
    return _flat(re.sub(r"^(?:the|a|an|my)\s+", "", text.strip(), flags=re.I))


def _items(note_id: int, content: str) -> list[Item]:
    lines = list(_LINE.finditer(content))
    names = [m["item"].strip("*_ ") for m in lines]
    return [Item(name, i, names, note_id, content, (m["box"] or "")) for i, (m, name) in enumerate(zip(lines, names, strict=True))]


def _said(item: Item) -> str:
    """The item, its place in its list, and what else is there."""
    others = [n for i, n in enumerate(item.of) if i != item.at]
    beside = f" Also there: {realise.join_items(others)}." if 0 < len(others) <= 5 else ""
    ticked = " It is ticked off." if item.box.strip() else ""
    return f"{quote_marks.quoted(item.text)} is number {item.at + 1} of {len(item.of)} in {ask_focus._cited(item.note_id, item.content).removeprefix('from ')}.{ticked}{beside}"  # noqa: SLF001


def _told_elsewhere(item: Item, notes: list) -> tuple[int, str] | None:
    """Another note that names the thing: what is known of it is there."""
    key = _key(item.text)
    return next(((i, c) for i, c in _may_say(notes, key) if i != item.note_id and f" {key} " in f" {_flat(c)} "), None)


def _may_say(notes: list[tuple[int, str]], key: str) -> Iterator[tuple[int, str]]:
    """The notes that hold the longest word of `key` at all: the rest are not taken apart to find out they do not."""
    longest = max(key.split(), key=len, default="")
    return ((i, c) for i, c in notes if longest in c.casefold())


def _notes(session: Session) -> list[tuple[int, str]]:
    from tessellate.repo import visible_notes

    return [(row.id, row.content or "") for row in visible_notes.texts(session)]


def followed(session: Session, question: str, history: list[dict] | None) -> str:
    """"The second one" after an answer that listed one note's lines: that line; "" for any other turn."""
    n = _place(question)
    listed = [m["item"] for m in _LINE.finditer(str((history or [{}])[-1].get("answer") or ""))]
    ids = ask_focus._framed(history).get("note_ids") or []  # noqa: SLF001
    if n is None or len(listed) < 2 or len(ids) != 1 or n > len(listed):
        return ""
    return _nth(_notes(session), ids[0], listed[n - 1 if n > 0 else n])


def _place(question: str) -> int | None:
    asked = _NTH.match(question or "")
    return PLACES_IN_LIST.get(asked["n"].lower()) if asked else None


def _nth(notes: list[tuple[int, str]], note_id: int, line: str) -> str:
    """The note's item that the answer's line showed, and where more of it is written."""
    item = next((i for i in _items(note_id, dict(notes).get(note_id, "")) if _key(i.text) == _key(line)), None)
    if item is None:
        return ""
    more = _told_elsewhere(item, notes)
    return _said(item) + (f" You wrote more of it, {ask_focus._cited(*more).removeprefix('from ').replace('your ', 'in your ', 1)}." if more else "")  # noqa: SLF001


def said(session: Session, question: str, now: datetime, words: ask_claim.Words) -> tuple[str, int, str] | None:  # noqa: ARG001
    """(the answer, the list's note, the thing) when the thing asked about is a line of one list and no other note names it."""
    asked = _ABOUT.match(question or "")
    thing = _key(asked["thing"]) if asked else ""
    if not thing:
        return None
    notes = _notes(session)
    found = [i for note_id, content in _may_say(notes, thing) for i in _items(note_id, content) if _key(i.text) == thing]
    if len(found) != 1 or len(found[0].of) < 2 or _told_elsewhere(found[0], notes) or thing in _key(ask_focus._cited(found[0].note_id, found[0].content)):  # noqa: SLF001
        return None
    return _said(found[0]), found[0].note_id, found[0].text
