"""L-general-3052: a day in a note edited after it was made is read from the edit."""

from __future__ import annotations

from datetime import date

from tessellate.ai import factgraph


def test_a_day_written_in_a_later_edit_is_this_year():
    note = {"created_at": "2026-11-21", "updated_at": "2026-12-10", "content": "Decided with Priya on 9 December."}
    days = {f.when[0] for f in factgraph.facts(note) if f.kind == "date"}
    assert days == {date(2026, 12, 9)}
