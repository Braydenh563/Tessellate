"""The notes behind the composer audit 2026-12-12 row 11 (L-chat-480): a
guide note and study notes whose words are also app words, and a week of
moods. Fixed clock: Saturday 12 December 2026, 10:00."""

from __future__ import annotations

from datetime import datetime

NOW = datetime(2026, 12, 12, 10, 0)

#: (made, category, tags, content)
NOTES = [
 ("2026-11-20T10:00","Self",["social-skills"],"# Social skills guide\n\nTo start a conversation, ask an open question about something you both can see. Listen for a detail and ask about it."),
 ("2026-11-02T10:00","Uni",["physics"],"# Physics revision\n\nNewton's second law: force equals mass times acceleration. Momentum is conserved in a closed system."),
 ("2026-12-09T20:00","Journal",["mood"],"Felt really happy after the climbing session with Sam."),
 ("2026-12-10T21:00","Journal",["mood"],"The walk by the river made me happy, the light was lovely."),
 ("2026-12-11T09:00","Work",["atlas"],"Atlas review moved to Monday."),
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
