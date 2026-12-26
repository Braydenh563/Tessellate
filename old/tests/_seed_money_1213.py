"""The 1212 notebook (`tests/_seed_composer_1212`) with more money in it
(L-chat-628): December spending said in sentences, a refund and a debt that
are not spending, and an older rent so the rent has moved twice. The shared
seed is not edited (three lanes read it); this adds to it."""

from __future__ import annotations

from datetime import datetime

from tests._seed_composer_1212 import NOW, NOTES, seed as seed_1212

__all__ = ["NOW", "NOTES", "MORE", "seed", "as_dicts"]

#: (made, category, tags, content)
MORE = [
 ("2026-12-04T18:00", "Money", ["spending"], "Paid $62 for groceries at the market."),
 ("2026-12-06T20:00", "Money", ["spending"], "Spent $35 on eating out with Sam."),
 ("2026-12-07T12:00", "Money", ["spending"], "Got a $20 refund for the broken kettle."),
 ("2026-12-08T09:00", "Money", ["spending"], "I owe Jonas $40 for the concert tickets."),
 ("2026-06-01T10:00", "Money", ["rent"], "Rent is $1,700 a month."),
]


def seed(session) -> dict[str, int]:
    """The shared notebook, then `MORE`, dated as written; returns first line -> id."""
    from tessellate.entry import manager

    ids = seed_1212(session)
    for made, category, tags, content in MORE:
        entry = manager.create_entry(session, content, category_name=category, tags=tags)
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
        ids[content.split("\n", 1)[0].lstrip("# ")] = entry.id
    session.commit()
    return ids


def as_dicts(extra: bool = True) -> list[dict]:
    """The notes as the chat pool shapes them, with no database."""
    rows = NOTES + (MORE if extra else [])
    return [{"id": i, "content": c, "created_at": datetime.fromisoformat(made), "category": cat, "tags": tags}
            for i, (made, cat, tags, c) in enumerate(rows, 1)]
