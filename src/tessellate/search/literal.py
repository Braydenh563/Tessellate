"""The Notes list's filter box: every live note that holds the words as typed (INBOX 1525)."""

from __future__ import annotations

import json
import re

from sqlalchemy import LargeBinary, cast, func, or_, select
from sqlalchemy.orm import Session

from tessellate.core.database import LIKE_ESCAPE, Entry, like_escape
from tessellate.entry.cleantext import unaccented

#: One term of the Notes list's filter box, read as written: a `-`, then a "quoted phrase" or a word.
_LITERAL_TERM = re.compile(r'(-?)"([^"]+)"|(\S+)')
#: Past this many terms a filter box is a paste, and every term still narrows: the rest are dropped.
_LITERAL_TERMS_MAX = 24


def _literal_terms(q: str) -> tuple[list[str], list[str]]:
    """The words and phrases `q` must hold and the ones it must not, lowercased and without accents."""
    wanted, unwanted = [], []
    for sign, phrase, word in _LITERAL_TERM.findall(q[:2000])[:_LITERAL_TERMS_MAX]:
        if word.startswith("-") and len(word) > 1:
            sign, word = "-", word[1:]
        term = unaccented((phrase or word).strip().lower())
        if term and term != "-":
            (unwanted if sign else wanted).append(term)
    return wanted, unwanted


def _like(column, term: str):  # noqa: ANN001, ANN202
    return column.like(f"%{like_escape(term)}%", escape=LIKE_ESCAPE)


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
    wanted, unwanted = _literal_terms(q)
    if not (wanted or unwanted):
        return None
    query = select(Entry.id, Entry.content, Entry.tags).where(
        Entry.is_private == False,  # noqa: E712
        Entry.is_deleted == False,  # noqa: E712
        Entry.is_board == False,  # noqa: E712
        Entry.archived_at.is_(None),
    )
    #: SQLite's LIKE folds ASCII case only and no accents, so it narrows by the ASCII terms, keeps every note with a
    #: letter outside ASCII (more bytes than characters; an escape in the tags' JSON), and Python decides.
    beyond_ascii = or_(
        func.length(Entry.content) != func.length(cast(Entry.content, LargeBinary)), Entry.tags.contains("\\u", autoescape=True)
    )
    for term in (t for t in wanted if t.isascii()):
        query = query.where(or_(_like(Entry.content, term), _like(Entry.tags, term), beyond_ascii))
    found = []
    for entry_id, content, tags in session.execute(query):
        try:
            tag_text = " ".join(str(tag) for tag in json.loads(tags or "[]"))
        except (TypeError, ValueError):
            tag_text = ""
        held = unaccented(f"{content or ''} {tag_text}".lower())
        if all(term in held for term in wanted) and not any(term in held for term in unwanted):
            found.append(entry_id)
    return sorted(found)
