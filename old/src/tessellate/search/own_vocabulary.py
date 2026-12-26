"""The notebook's own words: what a typo fold must never rewrite (L-general-181).

The anything eval measured 3 of 10 of a notebook's own words rewritten
("bunnings" as "binnings", "signup" as "sign", "rest" as "reset") and
"recipt" corrected to "recipe" though the till receipt's caption says
"receipt": the corrector read only the notes' words. Two sets come from here:

* `indexed`: every word of a title or tag of every kind `search_index`
  holds outside the bin (a chat's apart), and a file's readings (its caption and the text read from it).
  The index never holds a private row, so a correction offered from these
  shows nothing private.
* `protected`: those, the category names outside private spaces and the
  entity names. These only stop a fold, so they are never shown.

Read once per change of the notebook (one fingerprint statement a call); the
protected words that are not words of the language go to `ai/own_words` for
the speller and the app-words fold.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Iterable

from sqlalchemy import text
from sqlalchemy.orm import Session

from tessellate.ai import own_words, typo_context, variants
from tessellate.core import deps

_WORD = re.compile(r"[^\W\d_]{3,}")
#: Rows whose body is a file's reading (caption, OCR); pictures are their own kind.
_READ_KINDS = frozenset({"file", "image"})
#: A chat is titled with the question it began with, slips and all: its words are no more the notebook's than the line
#: being typed is (L-chat-3247).
_OWN = "kind <> 'chat'"
_KEPT = f"{_OWN} AND instr(' ' || flags || ' ', ' deleted ') = 0"
#: One statement, the cost of asking whether anything changed.
_FINGERPRINT = text(
    "SELECT count(*), coalesce(max(rowid), 0), coalesce(sum(length(title)), 0) + coalesce(sum(length(tags)), 0),"
    " coalesce(sum(CASE WHEN kind IN ('file', 'image') THEN length(extra) END), 0),"
    " coalesce(sum(instr(' ' || flags || ' ', ' deleted ') > 0), 0),"
    " (SELECT count(*) FROM entities),"
    #: The categories themselves, so a rename is a change and `_read` need not ask for them again.
    " (SELECT group_concat(coalesce(workspace_id, '') || char(31) || name, char(30)) FROM categories)"
    f" FROM search_docs WHERE {_OWN}"
)
_lock = threading.Lock()
_cache: dict[str, tuple] = {}


def _words(*texts: str | None) -> set[str]:
    return {word.lower() for value in texts for word in _WORD.findall(value or "")}


def _read(session: Session, categories: str) -> tuple[frozenset[str], frozenset[str], frozenset[str], frozenset]:
    from tessellate.core.database import _private_space_ids

    indexed: set[str] = set()
    pairs: set[tuple[str, str]] = set()
    for title, tags, kind, body in session.execute(text(f"SELECT title, tags, kind, extra FROM search_docs WHERE {_KEPT}")):
        indexed |= _words(title, tags, body if kind in _READ_KINDS else None)
        said = re.findall(r"[^\W\d_]+", (title or "").lower())
        pairs.update(zip(said, said[1:]))
    protected = set(indexed)
    private = set(_private_space_ids(session))
    for space, _, name in (row.partition(chr(31)) for row in categories.split(chr(30))):
        if space not in private:
            protected |= _words(name)
    for (name,) in session.execute(text("SELECT name FROM entities WHERE merged_into IS NULL")):
        protected |= _words(name)
    #: A word of the language is already safe from the folds; only the rest is handed on.
    handed = frozenset(word for word in protected if not variants.is_english(word))
    return frozenset(indexed), frozenset(protected), handed, frozenset(pairs)


def _current(session: Session) -> tuple[frozenset[str], frozenset[str], frozenset]:
    key = str(session.get_bind().url)
    try:
        print_ = tuple(session.execute(_FINGERPRINT).one())
    except Exception:  # noqa: BLE001 - a database older than the search index
        return frozenset(), frozenset(), frozenset()
    with _lock:
        held = _cache.get(key)
    if not held or held[0] != print_:
        held = (print_, *_read(session, print_[-1] or ""))
        with _lock:
            _cache[key] = held
    if own_words.current() is not held[3]:
        own_words.remember(held[3])
    return held[1], held[2], held[4]


def indexed(session: Session) -> frozenset[str]:
    """Words a correction may offer: they are on screen in the notebook."""
    return _current(session)[0]


def protected(session: Session) -> frozenset[str]:
    """Words no fold may rewrite: the notebook's, and those of a line asked as typed."""
    given = typo_context.GIVEN.get()
    return _current(session)[1] | given if given else _current(session)[1]


def written(session: Session) -> tuple[frozenset[str], frozenset]:
    """`protected`, and the words that stand side by side in a title."""
    return _current(session)[1:]


_HOLDS = text(
    "SELECT title, tags, body FROM search_rows WHERE rowid IN (SELECT rowid FROM search_index WHERE search_index MATCH :word)"
    f" AND {_KEPT} LIMIT 40"
)


def spelt_so(session: Session, words: Iterable[str]) -> set[str]:
    """Those of `words` that something in the notebook spells just so: a board's "IaaS" and a note's "jr" are the
    person's words as much as a title's, and `written` holds the titles alone. The index finds them by their stem."""
    found = set()
    for word in words:
        just_so = re.compile(rf"\b{re.escape(word)}\b", re.I)
        if any(just_so.search(held or "") for row in session.execute(_HOLDS, {"word": f'"{word}"'}) for held in row):
            found.add(word)
    return found


_ENDINGS = ("ing", "ed", "es", "s", "ly", "er", "ate", "ion")


def stemmed_forms(term: str, least: int) -> list[str]:
    """The typed word as the index would hold it: with an ending off ("gardning" is "gardn" and "ing", one edit
    from the stem "garden"), and the Porter stem's last "y" as "i" or dropped "e" ("holidai", "receiv")."""
    bare = [term[: -len(end)] for end in _ENDINGS if term.endswith(end) and len(term) - len(end) >= least]
    return bare + [w[:-1] + "i" for w in (term, *bare) if w.endswith("y")] + [w[:-1] for w in (term, *bare) if w.endswith("e")]


def nearer(session: Session, term: str, real: str | None) -> str | None:
    """`real` (a note's word), or a word a title, tag or file reading holds
    when that is nearer by the typing distance: "recipt" is the till
    receipt's "receipt", not the banana bread's "recipe"."""
    from tessellate.ai import spelling

    best, best_d = real, (spelling.distance(term, real) if real else (1.0 if len(term) < 6 else 1.5) + 1e-9)
    for word in indexed(session):
        if word[0] != term[0] or abs(len(word) - len(term)) > 2 or word == real:
            continue
        d = spelling.distance(term, word)
        if d < best_d:
            best, best_d = word, d
    return best


def _forget() -> None:
    with _lock:
        _cache.clear()
    own_words.clear()


deps.register_cache_reset(_forget)
