"""A note that says what to revise first answers "what should I revise first?" (L-chat-7912)."""

from datetime import datetime, timezone

from tessellate.ai import composer_advice
from tessellate.entry import manager

NOW = datetime(2026, 8, 1, 9, tzinfo=timezone.utc)


def test_the_note_that_says_what_to_revise_first_is_said(session):
    manager.create_entry(session, "# Physics revision\n\nThe physics exam is on 20 August. Revise thermodynamics first, then optics.")
    session.commit()
    said = composer_advice.answer(session, "what should I revise first?", NOW)
    assert "Physics revision" in said
    assert "Revise thermodynamics first, then optics" in said
