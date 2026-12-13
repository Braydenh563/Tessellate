"""L-chat-334 (composer audit 2026-12-06, #18): the count in the head is the
count of the list shown under it."""

from __future__ import annotations

import datetime as dt

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask


def test_seven_matching_notes_do_not_head_six_paragraphs_as_seven_shown(client, session):
    for n in range(7):
        entry = manager.create_entry(session, f"# Mossy care {n}\n\nMossy needs misting on day {n}. Keep the terrarium shaded.", category_name="Pets", tags=["mossy"])
        entry.created_at = dt.datetime(2026, 11, 1 + n, 9)
    session.commit()
    said = _ask(client, "summarise my mossy notes", use_tools=False, notes_only=True, answer_from="notes")["text"]
    shown = said.count("\n- ")
    assert shown == 6, said
    assert "7 notes match" not in said or "first six" in said, said
    assert "And 1 more" in said, said
