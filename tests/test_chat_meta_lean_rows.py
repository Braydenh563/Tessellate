"""The stream's meta event sends note rows without their empty fields (L-general-513).

Measured with the stub model: 12 notes, a two-word answer, meta 8,972 bytes with every EntryOut
field on each row; the null, false, "" and {} fields were about 40 of 55 keys per row.
"""

from __future__ import annotations

import json

from tessellate.api.chat_meta import lean_row
from tessellate.entry import manager

#: Bytes the five rows of this notebook came to before the change (measured on the base commit).
BASE_META_BYTES = 8972


def _meta(client, question):
    with client.stream("POST", "/chat/stream", json={"question": question}) as response:
        events = [json.loads(line) for line in response.iter_lines() if line.strip()]
    return next(e for e in events if e["type"] == "meta")


def test_meta_rows_carry_no_empty_fields(client, session):
    for i in range(12):
        manager.create_entry(session, f"Gym {i}\n\nPush day: bench press and dips. " + "squat deadlift row " * 30)
    session.commit()
    meta = _meta(client, "gym push day")
    assert meta["raw_results"]
    for row in meta["raw_results"]:
        assert {"id", "content", "category", "tags"} <= set(row)
        assert not [k for k, v in row.items() if v is None or v is False or v == "" or v == {}], row
    assert len(json.dumps(meta)) < BASE_META_BYTES * 0.7


def test_lean_row_keeps_zero_lists_and_values():
    row = {"a": None, "b": False, "c": "", "d": {}, "e": 0, "f": [], "g": "x", "h": True}
    assert lean_row(row) == {"e": 0, "f": [], "g": "x", "h": True}
