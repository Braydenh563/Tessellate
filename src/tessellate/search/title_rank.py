"""One reading of a title against what was typed (L-general-127).

A title that is exactly what the person typed is the answer; a title that
starts with it is the next best; every other match follows. Search, the
palette, the finder (all three ask `engine.search`) and chat's note retrieval
(`search_manager`) all rank through this, so they cannot disagree about which
note "Titled note 1" means. The `[[` picker is written in JavaScript
(`editorLinkMatches`, editor.js) and keeps the same three steps.

Why it exists: bm25 was normalised against the best row of the result set, so
every note that held the typed words once scored the same 0.5, and the note
named exactly that sat at 18 of 39, below "Titled note 191".
"""

from __future__ import annotations

import re
from datetime import date

from tessellate.core import text_memo
from tessellate.entry.properties import strip as strip_properties

#: Nothing alike, the title starts with the words, the title is the words.
NONE, PREFIX, EXACT = 0, 1, 2

#: How far the raw bm25 of a title match is pushed toward "better", in multiples
#: of the best raw score of the result set. Applied before the score is
#: normalised, so the hit's own score and its "matched the title" reason agree
#: with where it is listed.
_LIFT = {PREFIX: 1.0, EXACT: 2.0}

_NOT_WORD = re.compile(r"[\W_]+")


def plain(text: str | None) -> str:
    """Lowercase words with one space between them: how a title and a query meet."""
    return _NOT_WORD.sub(" ", (text or "").lower()).strip()


@text_memo.lru(4096)
def flat(content: str) -> str:
    """A note's text with each run of marks one space, for finding a phrase in it; kept by the text, as every
    keyword search flattened every hit again (L-general-2440)."""
    return re.sub(r"\W+", " ", content.lower())


def tier(title: str | None, typed: str | None) -> int:
    """EXACT when the title is the typed words, PREFIX when it starts with them, else NONE.

    The last typed word may be unfinished (a palette sees every keystroke), so
    a prefix may end mid-word: "titled note 1" opens "Titled note 10".
    """
    wanted, name = plain(typed), plain(title)
    if not wanted or not name:
        return NONE
    if name == wanted:
        return EXACT
    return PREFIX if name.startswith(wanted) else NONE


def lifted(raw: float, best: float, level: int) -> float:
    """A raw bm25 score (negative, lower is better) moved toward better by the title tier.

    `best` is the best raw score of the result set. With no match to rank by
    (0.0, a filter-only search) nothing moves.
    """
    return raw + best * _LIFT.get(level, 0.0) if best < 0 else raw


def lift_rows(rows: list[dict], best: float, typed: str) -> tuple[list[dict], list[int]]:
    """The rows with a title match's raw score lifted, and each row's tier (the list `listed` sorts by).

    Lifted before the score is normalised, and the tier also leads the sort: normalised, a hundred notes holding
    the words once all score the same, and only the tier tells them apart."""
    levels = [tier(row["title"], typed) for row in rows]
    return [{**row, "score": lifted(row["score"], best, level)} for row, level in zip(rows, levels, strict=True)], levels


def listed(made: list) -> list:
    """The hits of `(hit, tier)` pairs, best tier first, then by score; a tie lists the newest first, whatever
    its kind (ties used to go by kind name, so every bookmark led every note; L-search-10651). A day still to come
    (a reminder's) is not "newest": it lists after what has been written, or next month's chores would lead."""
    today = date.today().isoformat()

    def written(pair: tuple) -> tuple[str, int]:
        day = pair[0].row["written"] or ""
        return ("" if day[:10] > today else day), pair[0].ref_id

    newest = sorted(made, key=written, reverse=True)
    return [hit for hit, _level in sorted(newest, key=lambda pair: (-pair[1], -pair[0].score))]


def title_first(items: list, typed: str | None, title_of) -> list:  # noqa: ANN001
    """`items` with the exact-title ones, then the prefix ones, then the rest; each group keeps its order."""
    return sorted(items, key=lambda item: -tier(title_of(item), typed))


def opening(content: str | None, limit: int = 120) -> str:
    """A note's own title: its first line, less the heading marker.

    A note opening with properties is named by what follows them (KG4); the
    fence line itself ("---") was a result's title. The index stores this as
    the note's title column, and chat's note search reads it the same way.
    """
    for line in strip_properties(content or "").splitlines():
        stripped = line.strip().lstrip("#").strip()
        if stripped:
            return stripped[:limit]
    return ""
