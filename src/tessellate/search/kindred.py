"""The notes that say the same things as a piece of writing, by the words they share and nothing else.

"Similar notes" compares two vectors, so with no search model on the computer it found nothing: the third sourdough
note knew nothing of the first two. This reads the full-text index instead, for a saved note and for one still being
written (`POST /entries/close`), and says which words it went by.

A word counts by how few notes hold it (the ranker's own idf, `long_question`), once however often it is said, and an
everyday word ("moved", "wall") for half. One shared word joins two notes only when it is what both are about: a tag of
both that both say, or in each a name or the heading. Two do when one of them is not an everyday word, and three do. Precision first:
no row beats a wrong one under somebody's writing.
"""

from __future__ import annotations

import logging
import math
import re
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from tessellate.ai.common_words import WORDS
from tessellate.core.jsontext import json_list
from tessellate.core.sentence_end import SENTENCE_END
from tessellate.entry import link_wording
from tessellate.entry.manager_text import display_title
from tessellate.repo import visible_notes
from tessellate.search import engine, long_question

logger = logging.getLogger(__name__)

#: The start of a long piece says what it is about, and this many of its words are priced.
READ_CHARS = 6_000
PRICED = 60
#: The rarest of them are looked for (one index read each).
ASKED = 14
#: A word more notes than this hold says nothing about which: a share of the notebook, with a floor for a small one.
SHARE = 0.06
FLOOR = 6
#: A first line of up to this many words is a heading with no mark on it.
HEAD_WORDS = 4
#: What an everyday word is worth beside one that is not, and a word both notes are headed by beside one in the text.
EVERYDAY = 0.5
HEADED = 1.6
#: The candidates whose text is read, best first.
READ = 24
#: A row is kept when it has this much of the best one's score.
NEAR_BEST = 0.45
#: Two rows with this share of their words in common are one row.
SAME = 0.7


@dataclass(frozen=True)
class Kin:
    id: int
    title: str
    content: str
    written: datetime
    #: The words that joined them, rarest first, as that note writes them.
    words: tuple[str, ...]

    @property
    def reason(self) -> str:
        said = list(dict.fromkeys(self.words))[:2]
        return "Both say " + " and ".join(f"\u201c{w}\u201d" for w in said)


@dataclass(frozen=True)
class _Side:
    """What one of two notes is about."""

    heading: frozenset[str]
    tags: frozenset[str]
    #: The names it says, and every word it gives a capital: "Marek quoted" may be the name, "Ask Marek" is.
    names: set[str]
    capitals: set[str]
    said: set[str]

    @classmethod
    def of(cls, content: str, tags: Iterable[str]) -> _Side:
        start = content[:READ_CHARS]
        names, capitals = link_wording.names_in(start)
        words = frozenset(w for tag in tags for w in link_wording.tokens(tag))
        return cls(_heading(content), words, names, capitals, set(link_wording.tokens(start)))


def _everyday(word: str) -> bool:
    """A plain English word in any of its endings: "moved", "cheaper", "stopping", or done again: "rewrite"."""
    if word in WORDS or (word.startswith("re") and word[2:] in WORDS):
        return True
    for end in ("ing", "ed", "er", "est", "ly", "es", "s", "d"):
        base = word.removesuffix(end)
        if base != word and len(base) > 2 and (base in WORDS or base + "e" in WORDS or (base[-1] == base[-2] and base[:-1] in WORDS)):
            return True
    return False


def _heading(content: str) -> frozenset[str]:
    """What the note is headed by: its title less what follows a colon ("Ferryman: what does he do"), or the whole of a
    short one. A sentence that opens a note is no heading."""
    title = display_title(content)
    topic, colon, _rest = title.partition(":")
    head = topic if colon else title if content.lstrip().startswith("#") or len(title.split()) <= HEAD_WORDS else ""
    return frozenset(w for w in link_wording.tokens(head) if not link_wording.says_little(w))


def _asked(session: Session, content: str, mine: int) -> list[tuple[str, int, float]]:
    """(word, notes holding it besides this one, weight), rarest first. `mine` is 1 when the text is itself indexed."""
    seen = Counter(w for w in link_wording.tokens(content) if not link_wording.says_little(w))
    pool = sorted(seen, key=lambda w: (-seen[w], -len(w), w))[:PRICED]
    if not pool:
        return []
    total = long_question.index_size(session)
    most = max(FLOOR, int(total * SHARE))
    priced = []
    for word, holding in zip(pool, long_question.notes_with(session, pool)):
        others = holding - mine
        if 0 < others <= most:
            priced.append((word, others, math.log((total + 1) / (others + 0.5)) * (EVERYDAY if _everyday(word) else 1)))
    priced.sort(key=lambda row: (-row[2], row[0]))
    return priced[:ASKED]


def _holding(session: Session, word: str, drafts: bool) -> list[int]:
    params = {"word": f'"{word}"', "drafts": int(drafts)}
    #: The space as every other search reads it: one, or all of them but the hidden and the locked.
    space = " ".join(engine._space_clause(engine._session_space(session), params))  # noqa: SLF001
    rows = session.execute(
        text(
            "SELECT ref_id FROM search_index i JOIN search_docs d ON d.rowid = i.rowid "
            f"WHERE i.search_index MATCH :word AND d.kind = 'note' AND (d.flags LIKE '%draft%') = :drafts "
            f"AND instr(' ' || d.flags || ' ', ' deleted ') = 0 {space}"
        ),
        params,
    )
    return [int(r[0]) for r in rows]


def _joins(words: list[str], a: _Side, b: _Side) -> bool:
    """Whether the shared `words` are a subject both notes have, not a coincidence."""
    for w in words:
        #: A tag alone is a shelf ("health"), and its notes are one press away already: both have to say it too.
        if w in a.tags & b.tags and w in a.said & b.said:
            return True
        if _everyday(w):
            if {w} == a.heading == b.heading:
                return True
        elif w in a.heading & b.heading or (w in a.names | a.heading and w in b.capitals) or (w in b.names | b.heading and w in a.capitals):
            return True
    return len(words) > 2 or (len(words) == 2 and not all(_everyday(w) for w in words))


def _ranked(session: Session, content: str, mine: _Side, weights: dict[str, float], shared: dict[int, list[str]]) -> list[tuple[float, int, str, datetime]]:
    """(score, id, text, written) of the notes that share a subject with `content`, in no order. Only the likeliest are read."""
    first = sorted(shared, key=lambda i: (-sum(weights[w] for w in shared[i]), -i))[:READ]
    if not first:
        return []
    facets = visible_notes.facets(session, first)
    ranked = []
    for found, (body, written) in visible_notes.written(session, first).items():
        other = _Side.of(body, json_list(facets[found][0]))
        words = shared[found]
        if body.strip() == content.strip() or not _joins(words, mine, other):
            continue
        about = (mine.heading & other.heading) | (mine.tags & other.tags)
        ranked.append((sum(weights[w] * (HEADED if w in about else 1) for w in words), found, body, written))
    return ranked


def close_to(
    session: Session,
    content: str,
    *,
    tags: Iterable[str] = (),
    note_id: int | None = None,
    besides: Collection[int] = (),
    drafts: bool = False,
    limit: int = 3,
) -> list[Kin]:
    """The notes closest to `content`, best first, at most one of a name. `note_id` is the note it is, when it is saved. `drafts` looks
    among the drafts instead of the saved notes: the two are never linked."""
    mine = _Side.of(content, tags)
    try:
        #: A tag of the person's own ("lisbon") is looked for beside the words; a shelf's name ("health") says too little.
        own_tags = sorted(w for w in mine.tags if not _everyday(w))
        asked = _asked(session, "\n".join([content[:READ_CHARS], *own_tags]), 1 if note_id else 0)
        weights = {word: weight for word, _others, weight in asked}
        shared: dict[int, list[str]] = defaultdict(list)
        for word in weights:
            for found in _holding(session, word, drafts):
                shared[found].append(word)
    except Exception:  # noqa: BLE001  # an offer under the writing never fails the writing
        logger.debug("close_to: the index could not be read", exc_info=True)
        return []
    for out in {note_id, *besides} & shared.keys():
        del shared[out]
    ranked = _ranked(session, content, mine, weights, shared)
    ranked.sort(key=lambda row: (-row[0], -row[1]))
    return _best(ranked, display_title(content).casefold(), shared, limit)


def _best(ranked: list[tuple[float, int, str, datetime]], mine_title: str, shared: dict[int, list[str]], limit: int) -> list[Kin]:
    """The closest `limit` of the ranked notes, one of several that say the same."""
    out: list[Kin] = []
    kept: list[set[str]] = []
    for score, found, body, written in ranked:
        title = display_title(body)
        said = set(link_wording.tokens(body))
        #: One of several that say the same ("Buy: lemons, lentils" on three Saturdays) is enough: the newest.
        if score < ranked[0][0] * NEAR_BEST or title.casefold() == mine_title or any(len(said & k) >= SAME * len(said | k) for k in kept):
            continue
        kept.append(said)
        out.append(Kin(found, title, body, written, tuple(link_wording.as_written(w, body) for w in shared[found])))
        if len(out) == limit:
            break
    return out


_BREAK = re.compile(SENTENCE_END + r"\s+|\n+")
_MARKS = re.compile(r"^(?:[-*+]\s+(?:\[.\]\s+)?|\d+[.)]\s+|#+\s+|>\s*)")


def passage(kin: Kin, most: int = 140) -> str:
    """The sentence of the note that holds the most of the shared words, its title left out."""
    parts = [_MARKS.sub("", p.strip()) for p in _BREAK.split(kin.content)]
    parts = [p for p in parts if p and p != kin.title]
    if not parts:
        return ""
    words = [w.casefold() for w in kin.words]
    best = max(parts, key=lambda p: sum(w in p.casefold() for w in words))
    return best if len(best) <= most else best[: most - 1].rsplit(" ", 1)[0] + "\u2026"
