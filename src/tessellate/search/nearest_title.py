"""The nearest title to a search that found nothing (L-general-189).

"Nothing matched" left the person with a blank when a note was one word off:
the box said "sourdough feeding rota" and the note is titled "Sourdough
starter schedule". With no model, a title is near the words when its own words
meet them: the same word, a slip of it (the speller's distance), or a word that
names what it names (`ai/related_terms`). Titles come from the search index, so
a private row is never offered. Said only when at least one word of five letters
or more meets, or half of the words do, so a stray "the" is never a suggestion.
"""

from __future__ import annotations

import functools
import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from tessellate.ai import question_noise, related_terms

#: Titles read: the newest rows first, enough for any notebook and bounded.
MAX_TITLES = 6000
#: A single met word counts alone when it is this long.
LONG_WORD = 5
_WORD = re.compile(r"[^\W\d_]{3,}")


@functools.lru_cache(maxsize=16384)
def _forms(word: str) -> frozenset[str]:
    return frozenset(related_terms.forms(word))


def _reach(word: str, related: tuple[str, ...]) -> frozenset[str]:
    """Every form a title word may share to meet `word`: its own and its related words'. Built once per search, not
    once per title word (5,000 titles took 140 ms of CPU on a miss when each pair was formed again)."""
    return _forms(word).union(*(_forms(near) for near in related))


def _meets(word: str, title_words: list[str], reach: frozenset[str]) -> bool:
    for other in title_words:
        if _forms(other) & reach:
            return True
        if len(word) >= 4 and abs(len(word) - len(other)) <= 2 and other[0] == word[0] and question_noise.distance(word, other) <= question_noise.allowance(word):
            return True
    return False


def _met(words: list[str], joined: dict, related: dict, title: str) -> set[str]:
    """The typed words a title's words meet (a title's "sign up" is the typed "signup")."""
    title_words = _WORD.findall(title.lower())
    title_all = title_words + [a + b for a, b in zip(title_words, title_words[1:])]
    met = {word for word in words if _meets(word, title_all, related[word])}
    for run, parts in joined.items():
        if _meets(run, title_all, _forms(run)):
            met |= set(parts)
    return met


def _enough(met: set, said: int) -> bool:
    """At least half the words met, or one long word (a short word alone is a coincidence)."""
    return bool(met) and (len(met) / said >= 0.5 or any(len(word) >= LONG_WORD for word in met))


def _titles(session: Session, kinds: list[str], space: str | tuple[str, ...] | None) -> list:
    """The titles a search could have found: the ranked search's own filters, so nothing in the bin and nothing of a
    space this session is not reading is offered (audit 1222, a2)."""
    from tessellate.search import engine

    sql, params = ["SELECT kind, ref_id, title FROM search_docs WHERE 1 = 1"], {"n": MAX_TITLES}
    engine._narrow(sql, params, kinds, space or engine._session_space(session), None, None, (), ())  # noqa: SLF001
    return session.execute(text(" ".join([*sql, "ORDER BY rowid DESC LIMIT :n"])), params).all()


def nearest(session: Session, query: str, kinds: list[str] | None = None, space: str = "") -> dict | None:
    """`{"kind", "ref_id", "title"}` of the title nearest `query`, or None."""
    from tessellate.ai import plain_words

    said = [w for w in _WORD.findall(query.lower()) if w not in plain_words.PLAIN]
    words = list(dict.fromkeys(said))
    if not words:
        return None
    #: "sour dough" is the title's "sourdough": two typed words that run together are one more word, covering both.
    joined = {a + b: (a, b) for a, b in zip(said, said[1:])}
    related = {word: _reach(word, related_terms.related(word)) for word in words}
    best, best_key = None, (0.0, 0)
    for kind, ref_id, title in _titles(session, kinds or [], space):
        met = _met(words, joined, related, title or "")
        if not _enough(met, len(words)):
            continue
        key = (len(met) / len(words), -len(_WORD.findall(title or "")))
        if key > best_key:
            best, best_key = {"kind": kind, "ref_id": ref_id, "title": (title or "").strip()}, key
    return best
