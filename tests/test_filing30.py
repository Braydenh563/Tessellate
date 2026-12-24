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
#: 26 with an interview read as Career, uni as Education, a bill kind and a price a night read as a stay,
#: 28 once a study group or uni meeting (a meeting word beside a study setting) files with study, not Work (owner
#: 2026-12-21, L-general-1000). The 2 left are sensitive notes held for the person (decision 6: a tax link, a
#: hospital stay). A change ships only when this rises.
FLOOR = 28


#: The notes filed one after another into a notebook the person filed by hand (the app: its notes are
#: `user_filed`, each saved note joins the corpus before the next is read), L-general-1001. The app
#: measured 24 of 30 here against 26 of the same notes read all at once over auto-filed seeds; 26 once the price a night, the verb book and a rival of everyday words stopped costing the lead.
FLOOR_CUMULATIVE = 28


def _file_all(session, by_hand: bool = False, cumulative: bool = False) -> list[tuple[str, str, str, int, str]]:
    from tests.fakes import FakeEmbeddingService, FakeOllama

    deps.override_ai(ollama=FakeOllama(running=False), embeddings=FakeEmbeddingService(available=False))
    lexical_filing.forget_corpus()
    for note in FIXTURE["seeded"]:
        manager.create_entry(session, note["content"], category_name=note["category"], tags=[]).user_filed = by_hand
    session.commit()
    rows = []
    for note in FIXTURE["notes"]:
        category, confidence, method = janitor.categorise(
            session, note["content"], deps.get_embeddings(), deps.get_model_manager(), deps.get_ollama()
        )
        rows.append((note["want"], category or manager.UNCATEGORISED, method, confidence, note["content"]))
        if cumulative:
            manager.create_entry(session, note["content"], category_name=category or manager.UNCATEGORISED, tags=[])
            session.commit()
    return rows


def score(session, by_hand: bool = False, cumulative: bool = False) -> tuple[int, list[tuple[str, str, str, int, str]]]:
    rows = _file_all(session, by_hand, cumulative)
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


def test_filing_one_note_after_another_over_a_hand_filed_notebook_scores_at_least_its_floor(app_state, session):
    """L-general-1001: the app files in save order over notes the person filed, so each filed note
    joins the vote of the next. Measured 24 of 30 before (Sleep 7.5 hours, felt great and the Kyoto ryokan note waited)."""
    right, rows = score(session, by_hand=True, cumulative=True)
    for want, got, method, confidence, content in rows:
        print("OK " if got in want.split("|") else "BAD", got, confidence, method, "|", want, "|", content[:50].replace("\n", " / "))
    print(f"\nFILING30 CUMULATIVE: {right} of {len(rows)}")
    assert right >= FLOOR_CUMULATIVE


def test_a_note_left_unfiled_that_the_words_would_now_file_says_it_waits(app_state, session):
    """L-general-875: a note that waited at its save is read again later, by
    which time the notebook may file it. The line then said the category's
    reason ("Saved in Uncategorised: it shares sleep with ... Health"), which
    is no reason to wait. It says it is not sure, with that category first."""
    from tessellate.entry import service

    _file_all(session)
    content = FIXTURE["notes"][0]["content"]
    entry = manager.create_entry(session, content, category_name=None, tags=[])
    session.commit()
    would = lexical_filing.filing_call(session, content, exclude_entry_id=entry.id)
    assert would.category == "Courses & Study"
    status = service.filing_status(session, entry)
    assert (status["filed_by"], status["category"]) == ("none", manager.UNCATEGORISED)
    assert status["suggestions"][0] == "Courses & Study"
    assert status["waits_why"] == lexical_filing.NOT_SURE_WHY == "Not sure where this goes, so it waits for you to choose."


def test_a_study_meeting_files_with_study_and_a_work_meeting_stays_work():
    """L-general-1000 (owner 2026-12-21): the meeting word beside a study setting is a study meeting; the rest are not."""
    from tessellate.ai import filing_first

    study = (
        "Study group meeting Tuesday 5pm, agenda: past papers",
        "Uni tutorial meeting moved to Thursday, agenda attached",
        "Meeting with group Monday 4pm library level 2. Agenda: split the ratio section, pick a slides template.",
    )
    work = (
        "Meeting with the client Monday 4pm. Agenda: Q3 budget, hiring plan, launch date for the new pricing",
        "Team meeting agenda: sprint review, retro, release notes for the August build and the staffing gaps",
        "Group chat with the library about overdue books",
    )
    assert [filing_first.kind_of(t) for t in study] == ["study meeting"] * 3
    assert [filing_first.kind_of(t) for t in work] == [None] * 3
