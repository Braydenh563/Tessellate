"""The words two or more of the person's own notes and documents use, for the
spelling second opinion (INBOX 1731; `api/routes_spelling.py`). Private notes,
private documents and every row of a private space never contribute, open or
shut: the checker's silence about a word must say nothing about a private note.
"""

from __future__ import annotations

import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.core import text_memo
from tessellate.core.database import Document, Entry, _private_space_ids, writes
from tessellate.core.read_scope import scope

#: A word as a person writes it: letters, with an inner apostrophe.
_WORD = re.compile(r"[A-Za-z][A-Za-z']*[A-Za-z]|[A-Za-z]")
#: Most rows read and most words sent: the list is a convenience, so a very
#: large notebook gets its most recently written part rather than a slow call.
MAX_ROWS = 3000
MAX_WORDS = 20000
MAX_CHARS_PER_ROW = 20000


_VOWELS = "aeiou"


def _a_slip(word: str, english: frozenset) -> bool:
    """`word` is not English and one usual slip away from a word that is: two neighbours
    swapped ("recieved"), one vowel for another ("seperate"), a doubled letter dropped or
    added ("begining"). Such a word repeated is a habit, not a word, so it is never vouched
    for (L-documents-188); "arvo" and "doco" have no such neighbour."""
    if not english or word in english:
        return False
    for i in range(len(word)):
        if i + 1 < len(word) and word[:i] + word[i + 1] + word[i] + word[i + 2 :] in english:
            return True
        if word[i] in _VOWELS and any(word[:i] + v + word[i + 1 :] in english for v in _VOWELS if v != word[i]):
            return True
        if word[:i] + word[i] + word[i:] in english or (i and word[i] == word[i - 1] and word[:i] + word[i + 1 :] in english):
            return True
    return False


_KEPT = text_memo.Rows(4)


def own_words(session: Session) -> list[str]:
    """Words at least two non-private notes or documents use (two uses in one, the document
    being checked among them, vouch for nothing), less the usual slips of English words.
    Read again only when a note, a document or a space was written (0.14 s at 3,250 rows)."""
    private_spaces = _private_space_ids(session)
    key = (scope(session), tuple(sorted(private_spaces)), writes(Entry), writes(Document))
    if session.new or session.dirty or session.deleted:
        return _own_words(session, private_spaces)
    kept = _KEPT.get(key)
    return list(kept if kept is not None else _KEPT.put(key, tuple(_own_words(session, private_spaces))))


def _own_words(session: Session, private_spaces) -> list[str]:  # noqa: ANN001
    from tessellate.ai import variants

    counts: Counter[str] = Counter()

    def feed(*texts: str | None) -> None:
        seen: set[str] = set()
        for text in texts:
            for word in _WORD.findall((text or "")[:MAX_CHARS_PER_ROW]):
                folded = word.lower()
                if folded.endswith("'s"):
                    folded = folded[:-2]
                if 2 <= len(folded) <= 30:
                    seen.add(folded)
        counts.update(seen)

    entries = select(Entry.content).where(Entry.is_private.is_(False))
    documents = select(Document).where(Document.is_private.is_(False))
    if private_spaces:
        entries = entries.where(Entry.workspace_id.not_in(private_spaces))
        documents = documents.where(Document.workspace_id.not_in(private_spaces))
    for (content,) in session.execute(entries.order_by(Entry.id.desc()).limit(MAX_ROWS)):
        feed(content)
    for document in session.scalars(documents.order_by(Document.id.desc()).limit(MAX_ROWS)):
        feed(document.title, document.content)
    english = variants._english_set() | variants.short_english()
    return sorted(word for word, seen in counts.most_common(MAX_WORDS) if seen >= 2 and not _a_slip(word, english))
