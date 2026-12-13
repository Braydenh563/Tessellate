"""The 1212 composer notebook plus more runs, for L-chat-629 (runs as
queryable records): a two-line running log, a parkrun, a race, a jog given in
miles and minutes, and two notes that cover ground but are no runs (a drive,
a walk). The shared seed is not edited; this adds to it. Clock as there."""

from __future__ import annotations

from datetime import datetime

from tests._seed_composer_1212 import NOW, seed as seed_1212

__all__ = ["NOW", "RUN_NOTES", "seed"]

#: (made, category, tags, content)
RUN_NOTES = [
 ("2026-09-14T08:00", "Health", ["running"], "Running log\n- 6 Sep: 10km in 58:02 at Victoria Park\n- 13 Sep: 8k in 44:30"),
 ("2026-10-18T12:00", "Health", ["running"], "Half marathon race: 21.1km in 1:58:40. Legs gone."),
 ("2026-11-29T09:30", "Health", ["running"], "Parkrun this morning, 5k in 26:55 in Hyde Park. New PB."),
 ("2026-12-06T08:00", "Health", [], "Easy jog, 3.1 miles in 31 minutes around the lake."),
 ("2026-11-21T18:00", "Travel", ["wedding"], "Drove 120km to Bath for the wedding."),
 ("2026-12-02T14:00", "Personal", [], "Walked 5km with Sam after lunch."),
]


def seed(session) -> dict[str, int]:
    """The 1212 notes and `RUN_NOTES`, dated; returns first line -> id."""
    from tessellate.entry import manager

    ids = seed_1212(session)
    for made, category, tags, content in RUN_NOTES:
        entry = manager.create_entry(session, content, category_name=category, tags=tags)
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
        ids[content.split("\n", 1)[0]] = entry.id
    session.commit()
    return ids
