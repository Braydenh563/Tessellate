"""The companion remarks' numbers, as counted by the notebook (L-chat-312); pure, no session."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass



@dataclass(frozen=True)
class Counts:
    """What the notebook holds, counted in SQL (`api/remarks_proactive._counts`): a remark's number is never
    the size of the capped scan it was read from (L-chat-312: "121 notes this week" with 642 written)."""

    week: int
    week_by_category: dict
    mentioning: Callable[[str], int] | None = None  # notes in the last `composer_voice.PATTERN_DAYS` with the word
    tagged: Callable[[str], int] | None = None  # ...filed under the tag


def counted(seen: int, count: Callable[[str], int] | None, what: str) -> int:
    """The count the notebook gives, never fewer than the notes seen (a stem the SQL word misses)."""
    return max(seen, count(what)) if count else seen


def week_top_category(week: list, total: int, counts: Counts | None) -> tuple[str, int] | None:
    """(category, a shown note id) when over half the week's notes (`NoteView`s) share one, else None."""
    cats = Counter(counts.week_by_category) if counts else Counter(str(w.note.get("category") or "") for w in week if w.note.get("category"))
    top = cats.most_common(1)[0] if total > 2 and cats else None
    shown = next((w.id for w in week if w.note.get("category") == top[0]), None) if top else None
    return (top[0], shown) if top and top[1] * 2 > total and shown is not None else None
