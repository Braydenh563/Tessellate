"""The notes behind the composer audit 2026-12-12 row 9 (L-chat-478): the
lines whose clauses the templates cut into broken sentences. Fixed clock:
Saturday 12 December 2026, 10:00."""

from __future__ import annotations

from datetime import datetime

NOW = datetime(2026, 12, 12, 10, 0)

#: (made, category, tags, content)
NOTES = [
 ("2026-12-07T09:00","Work",["meetings"],"Standup notes\nYou need to send the Q4 report draft to Dana by Wednesday 9 December."),
 ("2026-11-01T10:00","Uni",["exam"],"# Exam timetable\n\nCloud computing: 24 November, 9am, Hall B\nStatistics: 27 November, 2pm, Hall C"),
 ("2026-12-01T10:00","Money",["groceries"],"Prices: you spent $84 on groceries this week."),
 ("2026-10-15T10:00","Travel",["japan"],"Kyoto: Fushimi Inari, Kinkaku-ji, Gion"),
 ("2026-11-10T10:00","Ideas",["voice-memo"],"What if voice memos were summarised each week into one note?"),
 ("2026-09-05T10:00","Quotes",["quote"],"\"We do not rise to the level of our goals. You fall to the level of your systems.\""),
 ("2026-10-20T10:00","Food",["recipe"],"# Lasagne\n\nLayer the pasta, ragu and bechamel. Bake for 40 minutes."),
 ("2026-08-14T10:00","Uni",["degree"],"What your notes leave out is the second year of your double degree, however."),
]


def seed(session) -> dict[str, int]:
    """Create the notes dated as the audit dated them; returns first line -> id."""
    from tessellate.entry import manager

    ids: dict[str, int] = {}
    for made, category, tags, content in NOTES:
        entry = manager.create_entry(session, content, category_name=category, tags=tags)
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
        ids[content.split("\n", 1)[0].lstrip("# ")] = entry.id
    session.commit()
    return ids
