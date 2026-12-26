"""The 1212 notebook's reminders (`tests/_seed_composer_1212.REMINDERS`) plus
two ticked off, one of them this month, so a question about finished reminders
has rows to read (LEDGER L-chat-630). The clock is the 1212 seed's: Saturday
12 December 2026, 10:00."""

from __future__ import annotations

from datetime import datetime

from tests._seed_composer_1212 import seed_reminders

#: (text, due, made, done at)
DONE = [
 ("Book flights to Tokyo", "2026-11-20T09:00", "2026-11-01T10:00", "2026-11-19T18:00"),
 ("Renew gym membership", "2026-12-05T09:00", "2026-11-28T10:00", "2026-12-04T08:30"),
]


def seed_done(session) -> None:
    """The seven open reminders and the two finished ones."""
    from tessellate.core.database import Reminder

    seed_reminders(session)
    for text, due, made, done in DONE:
        row = Reminder(text=text, due_at=datetime.fromisoformat(due), created_at=datetime.fromisoformat(made))
        row.done = True  # the listener stamps `done_at` with the clock; the seed's own day follows
        row.done_at = datetime.fromisoformat(done)
        session.add(row)
    session.commit()
