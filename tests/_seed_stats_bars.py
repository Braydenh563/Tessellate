"""Eight notes filed under three categories and four tags, dated on fixed days, for the share-bar tests."""

from __future__ import annotations

from datetime import datetime

NOW = datetime(2026, 11, 1, 12, 0)

#: (made, category, tags, content)
NOTES = [
    ("2026-10-28T09:00", "Courses & Study", ["physics"], "# Optics\nLenses bend light."),
    ("2026-10-20T09:00", "Courses & Study", ["physics", "maths"], "# Waves\nFrequency and period."),
    ("2026-10-10T09:00", "Courses & Study", ["physics"], "# Forces\nNewton's laws."),
    ("2026-10-02T09:00", "Courses & Study", ["maths"], "# Calculus\nLimits and derivatives."),
    ("2026-10-25T09:00", "Hobbies", ["garden"], "# Tulips\nPlant the bulbs in autumn."),
    ("2026-10-15T09:00", "Hobbies", ["garden", "baking"], "# Bread\nBake with a lid on."),
    ("2026-10-05T09:00", "Home", [], "# Boiler\nService is due in winter."),
    ("2026-10-01T09:00", None, [], "# Loose thought\nNothing filed."),
]


def seed(session) -> None:
    from tessellate.entry import manager

    for made, category, tags, content in NOTES:
        entry = manager.create_entry(session, content, category_name=category, tags=tags) if category else manager.create_entry(session, content, tags=tags)
        entry.created_at = entry.updated_at = datetime.fromisoformat(made)
    session.commit()
