"""Does a real model learn a person's own filing habits from corrections (LEDGER L-world-class-7735)?

Needs a real model (`pytest -m evals -s`, TESSELLATE_EVALS_URL and _MODEL). `fixtures/tagging/habits.json` holds four
habits that differ from the obvious choice while the obvious category exists: workouts under Health, recipes under
Home, work expenses under Work, reading notes under Ideas. Twenty notes are corrected, five a habit, and the other
twenty are filed as new notes, in two folds. Three filings of each: before any correction; with the corrected notes
moved but the prompt's corrections block left out; and with the block. The second against the third is what the block
itself earns for its tokens. The plain notes are ones the habits must not pull with them.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from sqlalchemy import select

URL = os.environ.get("TESSELLATE_EVALS_URL", "").strip()
MODEL = os.environ.get("TESSELLATE_EVALS_MODEL", "").strip()
SET = json.loads((Path(__file__).parent / "fixtures" / "tagging" / "habits.json").read_text(encoding="utf-8"))
HABITS = SET["habits"]
#: WORLD_CLASS_PLAN I7's gate: twenty corrections, ten points better on the notes held out.
GAIN_POINTS = 10
#: One plain note either way is a borderline note turning, not the corrections.
PLAIN_LOST_AT_MOST = 1


def test_the_habit_set_is_twenty_corrections_a_fold_and_never_the_obvious_choice():
    assert len(HABITS) == 40 and all(n["habit"] != n["obvious"] for n in HABITS)
    assert {n["obvious"] for n in HABITS} | {n["habit"] for n in HABITS} <= {n["category"] for n in SET["filed"]}


def _filed(session, client, notes: list[dict], wanted: str) -> tuple[int, int]:
    """How many of the notes the model files where the person would, and the characters of prompt it took."""
    from tessellate.ai import janitor, librarian
    from tessellate.core import deps
    from tessellate.core.database import Category
    from tessellate.entry import manager

    right = 0
    names = [name for name in session.scalars(select(Category.name)) if name != manager.UNCATEGORISED]
    chars = sum(len(librarian.filing_prompt(session, n["content"], names)) for n in notes)
    for note in notes:
        name, _sure, _method = janitor.categorise(session, note["content"], deps.get_embeddings(), deps.get_model_manager(), client)
        right += name.lower() == note[wanted].lower()
    return right, chars // len(notes)


@pytest.mark.evals
@pytest.mark.skipif(not (URL and MODEL), reason="no real model: export TESSELLATE_EVALS_URL and _MODEL")
@pytest.mark.parametrize("fold", [0, 1])
def test_twenty_corrections_teach_a_real_model_the_persons_habits(app_state, fake_embeddings, monkeypatch, fold):
    from tessellate.ai import learning, lexical_filing, librarian
    from tessellate.ai.openai_client import OpenAICompatClient
    from tessellate.core import deps
    from tessellate.entry import manager

    client = OpenAICompatClient(base_url=URL)
    if not client.is_running():
        pytest.fail(f"TESSELLATE_EVALS_URL is {URL} and nothing is answering there")
    deps.override_ai(ollama=client)
    config = deps.get_config()
    for key, value in {"llm_provider": "openai", "llm_base_url": URL, "chat_model": MODEL, "auto_file_sensitive": True}.items():
        config.set_preference(key, value)
    taught, held = HABITS[fold::2], HABITS[1 - fold :: 2]
    lexical_filing.forget_corpus()
    with deps.get_db().session() as session:
        for note in SET["filed"]:
            manager.create_entry(session, note["content"], category_name=note["category"])
        entries = [manager.create_entry(session, n["content"], category_name=n["obvious"]) for n in taught]
        for entry in entries:
            entry.filing_state = manager.AUTO_FILED
        session.commit()
        before, plain_before = _filed(session, client, held, "habit"), _filed(session, client, SET["plain"], "category")
        for note, entry in zip(taught, entries):
            manager.update_entry(session, entry, category_name=note["habit"], by_person=True)
        session.commit()
        moves = len(learning.corrections(session, kind="refile"))
        lexical_filing.forget_corpus()
        with monkeypatch.context() as patch:
            patch.setattr(librarian, "corrections_note", lambda *a, **k: "")
            moved = _filed(session, client, held, "habit")
        after, plain_after = _filed(session, client, held, "habit"), _filed(session, client, SET["plain"], "category")
    print(
        f"\n  habits, fold {fold}, {MODEL}: {moves} corrections, {len(held)} held out: {before[0]} right before, "
        f"{moved[0]} with the notes moved, {after[0]} with the corrections block too; plain {plain_before[0]} then "
        f"{plain_after[0]} of {len(SET['plain'])}; prompt {before[1]}, {moved[1]} and {after[1]} characters"
    )
    assert moves == len(taught)
    assert 100 * (after[0] - before[0]) / len(held) >= GAIN_POINTS
    assert plain_after[0] >= plain_before[0] - PLAIN_LOST_AT_MOST
