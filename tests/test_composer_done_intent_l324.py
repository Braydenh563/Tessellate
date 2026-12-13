"""L-chat-324 (composer audit 2026-12-06, #8): "need to buy" carries across the
continuation sentence, so a checklist item it names is not read as done."""

from __future__ import annotations

import datetime as dt

from tessellate.entry import manager
from tests.test_composer_route_688 import _ask

D = dt.datetime


def test_a_continuation_of_a_plan_does_not_mark_the_item_done(client, session):
    plan = manager.create_entry(session, "# Mossy supplies\n\n- [ ] Distilled water\n- [ ] Mister", category_name="Pets", tags=["mossy"])
    plan.created_at = D(2026, 11, 20, 9)
    later = manager.create_entry(session, "Need to buy a new spray bottle for mossy. Also more distilled water.", category_name="Pets", tags=["mossy"])
    later.created_at = D(2026, 11, 24, 9)
    session.commit()
    said = _ask(client, "what is on my mossy supplies list", use_tools=False, notes_only=True, answer_from="notes")["text"]
    assert "says so" not in said.lower() and "has none" in said.lower(), said
