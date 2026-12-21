"""Filing with no model on notes written the way the owner writes (L-general-1760).

`tests/fixtures/filing/notes_owner.json` is 60 short, lower-case, mixed-topic lines (5 in each of the
twelve categories of `notes.json`, written after the owner's audit notes, which are not in the repo).
They are filed two ways over the 120-note notebook: leave one out, and in arrival order (each note
joins the corpus after it is read, as the app saves them). A floor holds each; a change ships only
when neither falls.
"""

from __future__ import annotations

import json
from pathlib import Path

from tessellate.ai import lexical_filing
from tessellate.entry import manager

HERE = Path(__file__).parent / "fixtures" / "filing"
BASE = json.loads((HERE / "notes.json").read_text(encoding="utf-8"))
OWNER = json.loads((HERE / "notes_owner.json").read_text(encoding="utf-8"))
#: Measured over the 60, no model (2026-12-21): leave one out 40 right, 4 wrong; arrival order 41 right, 5 wrong; the rest abstain or are held.
FLOOR_LEAVE_ONE_OUT = 40
FLOOR_ARRIVAL = 41
#: Of the notes it files, this share must be right.
FLOOR_PRECISION = 0.75


def _seed(session, notes) -> list[int]:
    lexical_filing.forget_corpus()
    ids = [manager.create_entry(session, n["content"], category_name=n["category"]).id for n in notes]
    session.commit()
    return ids


def _count(match, note) -> tuple[int, int]:
    if not match:
        return 0, 0
    return int(match.name == note["category"]), int(match.name != note["category"])


def test_leave_one_out(session) -> None:
    ids = _seed(session, BASE + OWNER)[len(BASE):]
    right = wrong = 0
    for entry_id, note in zip(ids, OWNER):
        r, w = _count(lexical_filing.lexical_category(session, note["content"], exclude_entry_id=entry_id), note)
        right, wrong = right + r, wrong + w
    assert right >= FLOOR_LEAVE_ONE_OUT, (right, wrong)
    assert not (right + wrong) or right / (right + wrong) >= FLOOR_PRECISION, (right, wrong)


def test_arrival_order(session) -> None:
    _seed(session, BASE)
    right = wrong = 0
    for note in OWNER:
        r, w = _count(lexical_filing.lexical_category(session, note["content"]), note)
        right, wrong = right + r, wrong + w
        manager.create_entry(session, note["content"], category_name=note["category"])
        session.commit()
        lexical_filing.forget_corpus()
    assert right >= FLOOR_ARRIVAL, (right, wrong)
    assert not (right + wrong) or right / (right + wrong) >= FLOOR_PRECISION, (right, wrong)
