"""Filing with no model, measured the way a notebook grows (L-general-608): the notes arrive one
at a time, and a wrong or missing filing is put right by hand through the app's own move.

The leave-one-out numbers (`tests/test_filing_accuracy.py`) file each note against the other 119,
which no person's notebook ever is. Here the 120 notes of `tests/fixtures/filing/notes.json`
arrive in a fixed shuffled order into an empty notebook. Each is filed by `lexical_filing.filing_call`
from what is already there; a note it files right stays; any other is moved to its labelled
category with `POST /categories/move`, the correction the next filing learns from. Comments
in `lexical_filing.py` cited a `scratchpad/filing-tools/online.py` for this that did not exist.

The score is read on the second half (notes 61 to 120), when every category has notes to match.
A held sensitive note counts as not filed."""

from __future__ import annotations

import json
import random
from pathlib import Path

from tessellate.ai import lexical_filing
from tessellate.entry import manager

NOTES = json.loads((Path(__file__).parent / "fixtures" / "filing" / "notes.json").read_text(encoding="utf-8"))
NOTES = NOTES["notes"] if isinstance(NOTES, dict) else NOTES
SEED = 608
#: Measured 2026-12-20: 34 right, 8 wrong, 18 waiting of the last 60 (0.567 top-1; the lost
#: script's own number was 0.510). Two notes of room each way, so a real fall fails here.
FLOOR_RIGHT = 32
CAP_WRONG = 10


def _arrive(session, client) -> tuple[int, int, int]:
    """(filed right, filed wrong, left waiting) over the second half of the arrivals."""
    order = list(NOTES)
    random.Random(SEED).shuffle(order)
    right = wrong = waiting = 0
    for at, note in enumerate(order):
        call = lexical_filing.filing_call(session, note["content"])
        truth = note["category"]
        entry = manager.create_entry(session, note["content"], category_name=call.category)
        session.commit()
        if call.category != truth:
            moved = client.post("/categories/move", json={"entry_ids": [entry.id], "category": truth})
            assert moved.status_code == 200, moved.text
            session.expire_all()
        if at >= len(order) // 2:
            right += call.category == truth
            wrong += call.category not in (None, truth)
            waiting += call.category is None
    return right, wrong, waiting


def test_filing_as_notes_arrive_holds_its_floor(session, client):
    right, wrong, waiting = _arrive(session, client)
    assert right + wrong + waiting == len(NOTES) // 2
    assert right >= FLOOR_RIGHT, f"filed right {right} of 60 as the notes arrived (floor {FLOOR_RIGHT}); wrong {wrong}, waiting {waiting}"
    assert wrong <= CAP_WRONG, f"filed wrong {wrong} of 60 as the notes arrived (cap {CAP_WRONG}); right {right}, waiting {waiting}"
