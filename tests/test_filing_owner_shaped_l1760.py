"""Filing with no model over notes written the way the owner writes (L-general-1760).

`tests/fixtures/filing/notes_owner.json`: 69 notes, short, lower case, little punctuation, Australian
terms, typos, checklists, bare links, contact, spending and journal lines, over nine categories
(Money, People, Courses & Study, Hobbies, Home, Health, Work, Travel, Personal). Five carry
`"category": null`: too little to file, and the right answer is that the note waits. The labels
were written by reading each note alone, not by running the filer.

Two runs, the same harness as `test_filing_accuracy.py` (leave one out, `exclude_entry_id`) and
`test_filing_online_eval.py` (arrival in a fixed shuffled order into an empty notebook, a wrong or
missing filing put right through `POST /categories/move`), both through `lexical_filing.filing_call`
with no model. Scores are over the 64 notes that have a category; "wrong" is a note filed
confidently in another category, or a held-by-label note that was filed at all.

Measured 2026-12-20 (deterministic, run twice), of 64 labelled notes and 5 held-by-label:

| run | right | wrong | waiting | waiting, first chip right | held-by-label left waiting |
| --- | --- | --- | --- | --- | --- |
| leave one out | 30 (0.47) | 5 (0.07 of 69) | 30 | 12 | 4 of 5 |
| arrival order, whole run | 20 (0.31) | 8 (0.12 of 69) | 37 | 9 | 4 of 5 |

Floors sit two below right, one above wrong, three below right-plus-chip. Both are poorer than the
tidy 120 notes (0.60 and 0.57): the misses are logged as L-general-1770 (everyday words the notebook
has not met, and Health notes held for the person by decision 6) and L-general-1771 (one shared
common word filing a note wrongly). A fix that lifts these must raise the floors here in the same commit.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from tessellate.ai import lexical_filing
from tessellate.core import deps
from tessellate.entry import manager

NOTES = json.loads((Path(__file__).parent / "fixtures" / "filing" / "notes_owner.json").read_text(encoding="utf-8"))["notes"]
SEED = 1760
FLOOR_LOO_RIGHT = 28
CAP_LOO_WRONG = 6
FLOOR_LOO_SUGGESTED = 39
FLOOR_ARRIVAL_RIGHT = 18
CAP_ARRIVAL_WRONG = 9
FLOOR_ARRIVAL_SUGGESTED = 26


def _no_model() -> None:
    from tests.fakes import FakeEmbeddingService, FakeOllama

    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    lexical_filing.forget_corpus()


def _tally(rows: list[tuple[str | None, str | None, str | None, str]]) -> dict[str, int]:
    """right: filed in the labelled category; held_right: a null label left waiting;
    wrong: filed somewhere else (or a null label filed); waiting: labelled but left waiting;
    suggested: of those waiting, the first chip offered was the labelled category."""
    out = {"right": 0, "held_right": 0, "wrong": 0, "waiting": 0, "suggested": 0}
    for truth, got, first_chip, _ in rows:
        if truth is None:
            out["held_right" if got is None else "wrong"] += 1
        elif got is None:
            out["waiting"] += 1
            out["suggested"] += first_chip == truth
        else:
            out["right" if got == truth else "wrong"] += 1
    return out


def _row(note: dict, call) -> tuple:
    return (note["category"], call.category, call.choices[0][0] if call.choices else None, note["content"])


def leave_one_out(session) -> tuple[dict[str, int], list]:
    _no_model()
    ids = {}
    for i, note in enumerate(NOTES):
        if note["category"]:
            ids[i] = manager.create_entry(session, note["content"], category_name=note["category"], tags=[]).id
    session.commit()
    rows = []
    for i, note in enumerate(NOTES):
        call = lexical_filing.filing_call(session, note["content"], exclude_entry_id=ids.get(i))
        rows.append(_row(note, call))
    return _tally(rows), rows


def in_arrival_order(session, client) -> tuple[dict[str, int], list]:
    _no_model()
    order = list(NOTES)
    random.Random(SEED).shuffle(order)
    rows = []
    for note in order:
        call = lexical_filing.filing_call(session, note["content"])
        truth = note["category"]
        entry = manager.create_entry(session, note["content"], category_name=call.category, tags=[])
        session.commit()
        if call.category != truth and truth is not None:
            moved = client.post("/categories/move", json={"entry_ids": [entry.id], "category": truth})
            assert moved.status_code == 200, moved.text
            session.expire_all()
        rows.append(_row(note, call))
    return _tally(rows), rows


def test_the_owner_fixture_is_nine_categories_and_five_held() -> None:
    assert len(NOTES) == 69
    assert len({n["category"] for n in NOTES if n["category"]}) == 9
    assert sum(1 for n in NOTES if n["category"] is None) == 5


def test_leave_one_out_holds_its_floor(session) -> None:
    got, _rows = leave_one_out(session)
    assert got["right"] >= FLOOR_LOO_RIGHT, got
    assert got["wrong"] <= CAP_LOO_WRONG, got
    assert got["right"] + got["suggested"] >= FLOOR_LOO_SUGGESTED, got


def test_arrival_order_holds_its_floor(session, client) -> None:
    got, _rows = in_arrival_order(session, client)
    assert got["right"] >= FLOOR_ARRIVAL_RIGHT, got
    assert got["wrong"] <= CAP_ARRIVAL_WRONG, got
    assert got["right"] + got["suggested"] >= FLOOR_ARRIVAL_SUGGESTED, got
