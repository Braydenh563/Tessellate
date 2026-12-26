"""What a note being filed is shown of the past: the corrections and the filed notes that read like it.

It stands above both halves it reads, `learning` (what the person corrected) and `lexical_filing` (the notebook's
words), which would import each other if either held it. Read by `librarian.filing_prompt`.
"""

from __future__ import annotations

from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessellate.ai.learning import Correction, corrections
from tessellate.ai.lexical_filing import nearest_filed, tokens, without_pictures
from tessellate.core.database import Entry
from tessellate.entry import manager, manager_text


def closest(texts: list[str], text: str) -> list[int]:
    """The places in `texts` (newest first) of those that read like `text`, closest first; one with no telling word of
    it is left out. A word many of them say counts for less: "exam" in one says more than "today" in twelve."""
    wanted = set(tokens(without_pictures(text)))
    if not wanted:
        return []
    shared = [wanted.intersection(tokens(without_pictures(each))) for each in texts]
    said = Counter(word for words in shared for word in words)
    scores = [sum(1.0 / said[word] for word in words) for words in shared]
    return sorted((i for i, score in enumerate(scores) if score), key=lambda i: (-scores[i], i))


def related_moves(session: Session, text: str, limit: int) -> list[Correction]:
    """The refile corrections of notes that read like `text`, closest first."""
    moves = corrections(session, kind="refile")[::-1]
    return [moves[i] for i in closest([move.excerpt or "" for move in moves], text)[:limit]]


#: How many of the newest notes are read whole as possible neighbours of a note being filed.
NEWEST_READ = 200


def filing_evidence(
    session: Session, text: str, limit: int = 5, exclude_entry_id: int | None = None
) -> list[dict]:
    """What the next filing decision about `text` should see.

    Two kinds of row, deliberately in one list: the corrections that moved
    notes like this one, and the notes already filed that read like it. A
    prompt built from only the first has rules with no examples; from only the
    second, examples with no rules.

    Read by `librarian.filing_prompt` (WORLD_CLASS_PLAN I7's evidence half).
    A private note is never an example, since the rows end up in a prompt,
    and `exclude_entry_id` keeps a note being re-filed from being its own
    nearest neighbour.
    """
    out: list[dict] = [
        {"kind": "correction", "from": move.from_value or "", "to": move.to_value or "", "excerpt": move.excerpt}
        for move in related_moves(session, text, limit)
    ]
    quotable = select(Entry).where(
        Entry.is_deleted.is_(False),
        Entry.is_board.is_(False),
        Entry.is_private.is_(False),
        Entry.id != (exclude_entry_id or 0),
    )
    rows = session.scalars(quotable.order_by(Entry.id.desc()).limit(NEWEST_READ)).all()
    #: Past those, the ones that read most like it: the note that says where this goes may be years old.
    older = set(nearest_filed(session, text, exclude_entry_id)) - {entry.id for entry in rows}
    rows += session.scalars(quotable.where(Entry.id.in_(older)).order_by(Entry.id.desc())).all()

    texts = [" ".join(without_pictures(manager_text.readable_content(entry)).split()) for entry in rows]
    for i in closest(texts, text)[:limit]:
        entry = rows[i]
        out.append(
            {
                "kind": "neighbour",
                "entry_id": entry.id,
                "category": manager.category_name_for(session, entry),
                "excerpt": texts[i],
            }
        )
    return out
