"""The Notes list's filter box: every live note that holds the words as typed (INBOX 1525)."""

from __future__ import annotations

import json
import re
import unicodedata

from sqlalchemy import LargeBinary, cast, func, or_, select
from sqlalchemy.orm import Session

from tessellate.core.database import LIKE_ESCAPE, Entry, like_escape
from tessellate.search.query_habits import read_shouted

#: One term of the Notes list's filter box, read as written: a `-`, then a "quoted phrase" or a word.
_LITERAL_TERM = re.compile(r'(-?)"([^"]+)"|(\S+)')
#: Past this many terms a filter box is a paste, and every term still narrows: the rest are dropped.
_LITERAL_TERMS_MAX = 24
#: What `_fold` drops: combining accents, and the commas between thousands (the comma is matched first, so the
#: engine jumps from comma to comma instead of looking behind every character).
_THOUSANDS = r",(?<=\d,)(?=\d{3}(?!\d))"
_COMMAS = re.compile(_THOUSANDS)
_DROPPED = re.compile(r"[\u0300-\u036f]|" + _THOUSANDS)


def _fold(text: str) -> str:
    """Text as the filter compares it: the page's `foldText` (notes-list.js), so "luis" finds "Luís" and "18500" "18,500"."""
    if text.isascii():
        #: No accent to take off and nothing to compose: every note, on every key typed in the filter box.
        return _COMMAS.sub("", text).lower()
    return unicodedata.normalize("NFC", _DROPPED.sub("", unicodedata.normalize("NFD", text))).lower()


def _literal_terms(q: str) -> tuple[list[str], list[str]]:
    """The words and phrases `q` must hold and the ones it must not, lowercased and without accents."""
    wanted, unwanted = [], []
    for sign, phrase, word in _LITERAL_TERM.findall(q[:2000])[:_LITERAL_TERMS_MAX]:
        if word.startswith("-") and len(word) > 1:
            sign, word = "-", word[1:]
        term = _fold((phrase or word).strip())
        if term and term != "-":
            (unwanted if sign else wanted).append(term)
    return wanted, unwanted


def _may_hold(column, term: str):  # noqa: ANN001, ANN202
    """A row SQL cannot rule out: it holds the term as typed, or folding may change it (a byte past ASCII, or a
    number with a comma when the term has a digit)."""
    held = [
        column.like(f"%{like_escape(term)}%", escape=LIKE_ESCAPE),
        func.length(cast(column, LargeBinary)) != func.length(column),
        column.contains("\\u", autoescape=True),  # a tag's accent is an escape in its JSON
    ]
    if any(c.isdigit() for c in term):
        held.append(column.op("GLOB")("*[0-9],[0-9][0-9][0-9]*"))
    return or_(*held)


def _tag_text(stored: str | None) -> str:
    """The tags as words; most notes carry none, so none is parsed for them."""
    if not stored or stored == "[]":
        return ""
    try:
        return " ".join(str(tag) for tag in json.loads(stored))
    except (TypeError, ValueError):
        return ""


def match_ids(session: Session, q: str) -> list[int] | None:
    """Every live note whose text or tags hold each word and phrase of `q` as
    written (any case, with or without its accents, inside a word too: "oadmap" finds "roadmap", "zeta150"
    finds "zeta1500") and none of its `-words` (INBOX 1525 review).

    The Notes list's filter box is a literal text filter over the whole
    bodies its rows only hold the start of, never a question: no dates
    ("roadmap yesterday" asks for both words), no scopes, no stop words
    dropped ("the" is a word). The same rule as the list's own substring
    match, so the two agree on what each can see. Private notes are not read
    here (the list matches them on their own text). None when `q` names no
    term, so the caller keeps its own answer.
    """
    q, any_word = read_shouted(q)
    wanted, unwanted = _literal_terms(q)
    if not (wanted or unwanted):
        return None
    query = select(Entry.id, Entry.content, Entry.tags).where(
        Entry.is_private == False,  # noqa: E712
        Entry.is_deleted == False,  # noqa: E712
        Entry.is_board == False,  # noqa: E712
        Entry.archived_at.is_(None),
    )
    #: SQLite's LIKE folds ASCII case only, so it narrows by the ASCII terms and `_fold` decides.
    for term in (t for t in wanted if t.isascii() and not any_word):
        query = query.where(or_(_may_hold(Entry.content, term), _may_hold(Entry.tags, term)))
    found = []
    for entry_id, content, tags in session.execute(query):
        held = _fold(f"{content or ''} {_tag_text(tags)}")
        holds = any if any_word and wanted else all
        if holds(term in held for term in wanted) and not any(term in held for term in unwanted):
            found.append(entry_id)
    return sorted(found)
