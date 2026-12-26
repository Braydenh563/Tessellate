"""Source text: the card is drawn in the browser from a stored answer.

L-general-3130: forgotten notes are one daily card with Keep, Link and Not
again; a note opened or kept this month is not offered."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from tessellate.ai import resurface
from tessellate.entry import manager, opens
from tests._clock import pin_clock

JS = (Path(__file__).resolve().parents[1] / "frontend/js/dashboard-focus.js").read_text(encoding="utf-8")


def test_a_kept_note_rests(session, monkeypatch):
    pin_clock(monkeypatch, datetime(2026, 11, 2, 9, 0))
    old = datetime(2026, 5, 1, tzinfo=timezone.utc)
    made = [manager.create_entry(session, f"old note number {n}", tags=[]) for n in range(12)]
    for n, entry in enumerate(made):
        entry.created_at = old + timedelta(hours=n)
    session.commit()
    resurface.compute_scores(session)
    session.commit()
    first = resurface.for_day(session)[0]
    opens.record_open(session, first.id)
    session.commit()
    assert first.id not in [e.id for e in resurface.for_day(session)]


def test_the_card_has_the_three_answers():
    for name in ("Keep: leave it alone for a month", "Link it to another note", "Not again: stop showing this note here"):
        assert name in JS
    assert "actions.append(keep, link," in JS
