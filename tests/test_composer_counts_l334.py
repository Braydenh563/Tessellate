"""L-chat-334 (composer audit 2026-12-06, #18): the count in the head is the
count of the list shown under it."""

from __future__ import annotations

import datetime as dt

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask


def test_the_head_counts_the_notes_shown_under_it(client, session):
    for n in range(7):
        entry = manager.create_entry(session, f"# Mossy care {n}\n\nMossy needs misting on day {n}. Keep the terrarium shaded.", category_name="Pets", tags=["mossy"])
        entry.created_at = dt.datetime(2026, 11, 1 + n, 9)
    session.commit()
    said = _ask(client, "summarise my mossy notes", use_tools=False, notes_only=True, answer_from="notes")["text"]
    #: All seven since L-chat-7404; before it, six were shown and the head had to say so.
    assert said.startswith("You have seven notes tagged mossy:"), said
    assert said.count("\n- ") == 7, said
