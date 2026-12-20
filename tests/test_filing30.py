"""Filing accuracy over 30 everyday notes with no model (L-general-870).

`tests/fixtures/filing30.json`: the Fable audit's (2026-12-20) 30 notes, one per everyday kind, each
with the category (or categories) judged right, over a 40-note notebook in its 13 categories. Each
note is filed by the same path a save takes with no model (`janitor.categorise`, fake transport off,
embeddings off); a note left unfiled counts as Uncategorised. The audit measured 14 of 30
(10 unfiled, 6 wrong and applied); a filing change ships only when this score rises, and the
learning eval (`test_filing_learning_eval.py`, 43 of 47) must not fall.
"""

from __future__ import annotations

import json
from pathlib import Path

from tessellate.ai import janitor, lexical_filing
from tessellate.core import deps
from tessellate.entry import manager

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "filing30.json").read_text(encoding="utf-8"))
#: Measured on this fixture: 13 of 30 before `filing_first` and `filing_noise` (the audit had 14), 22 after,
#: 26 with an interview read as Career, uni as Education, a bill kind and a price a night read as a stay.
#: The 4 left: 3 sensitive notes held for the person (decision 6: a birthday, a tax link, a hospital stay)
#: and 1 wrong (Work for a study meeting). The row's target was 24; a change ships only when this rises.
FLOOR = 26


def _file_all(session) -> list[tuple[str, str, str, int, str]]:
    from tests.fakes import FakeEmbeddingService, FakeOllama

    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    lexical_filing.forget_corpus()
    for note in FIXTURE["seeded"]:
        manager.create_entry(session, note["content"], category_name=note["category"], tags=[])
    session.commit()
    rows = []
    for note in FIXTURE["notes"]:
        category, confidence, method = janitor.categorise(
            session, note["content"], deps.get_embeddings(), deps.get_model_manager(), deps.get_ollama()
        )
        rows.append((note["want"], category or manager.UNCATEGORISED, method, confidence, note["content"]))
    return rows


def score(session) -> tuple[int, list[tuple[str, str, str, int, str]]]:
    rows = _file_all(session)
    return sum(got in want.split("|") for want, got, *_ in rows), rows


def test_the_fixture_is_the_audits_thirty_notes_over_forty_seeded():
    assert (len(FIXTURE["notes"]), len(FIXTURE["seeded"])) == (30, 40)
    assert len({n["category"] for n in FIXTURE["seeded"]}) == 13


def test_filing_with_no_model_scores_at_least_the_floor(app_state, session):
    right, rows = score(session)
    for want, got, method, confidence, content in rows:
        mark = "OK " if got in want.split("|") else "BAD"
        print(mark, got, confidence, method, "|", want, "|", content[:50].replace("\n", " / "))
    print(f"\nFILING30: {right} of {len(rows)}")
    assert right >= FLOOR
