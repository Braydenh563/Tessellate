"""The I7 gate on a real model (LEDGER L-world-class-1026): twenty corrections lift filing accuracy by ten points.

Needs a real model (`pytest -m evals`, TESSELLATE_EVALS_URL and _MODEL). It is the protocol of
`tests/test_filing_learning_eval.py` (the 67 notes of `tests/fixtures/tagging/notes.json`, filed
leave-one-out, twenty synthetic refile corrections, accuracy read on the notes not taught) with the
chat model as the filer instead of the lexical filer, since the lexical one cannot reach +10.

Cost: one filing call per note before (67) and one per held-out note after (47), so about 114
model calls, each a full filing prompt. The twenty taught notes are the first twenty the model filed
wrongly; when it got fewer than twenty wrong they are topped up with the next notes in fixture order,
so the gate always teaches twenty and never fewer.
"""

from __future__ import annotations

import os

import pytest

from tests import _tag_eval

URL = os.environ.get("TESSELLATE_EVALS_URL", "").strip()
MODEL = os.environ.get("TESSELLATE_EVALS_MODEL", "").strip()
pytestmark = pytest.mark.skipif(not (URL and MODEL), reason="no real model: export TESSELLATE_EVALS_URL and _MODEL")
TAUGHT = 20
GATE_POINTS = 10


def _file(session, ids: list[int], notes: list[int], client) -> dict[int, bool]:
    """Whether the model files each note in its labelled category, with the note left out of its own evidence."""
    from tessellate.ai import janitor
    from tessellate.core import deps

    right = {}
    for i in notes:
        note = _tag_eval.NOTES[i]
        cat, _shown, _method = janitor.categorise(
            session, _tag_eval.body(note), deps.get_embeddings(), deps.get_model_manager(), client, exclude_entry_id=ids[i]
        )
        right[i] = cat.lower() == note["category"].lower()
    return right


@pytest.mark.evals
def test_twenty_corrections_lift_a_real_models_filing_by_ten_points(app_state, fake_embeddings):
    from tessellate.ai import learning
    from tessellate.ai.openai_client import OpenAICompatClient
    from tessellate.core import deps

    client = OpenAICompatClient(base_url=URL)
    if not client.is_running():
        pytest.fail(f"TESSELLATE_EVALS_URL is {URL} and nothing is answering there")
    deps.override_ai(ollama=client)
    config = deps.get_config()
    config.set_preference("llm_provider", "openai")
    config.set_preference("llm_base_url", URL)
    config.set_preference("chat_model", MODEL)
    with deps.get_db().session() as session:
        ids = _tag_eval.seed(session)
        first = _file(session, ids, list(range(len(ids))), client)
        wrong = [i for i, ok in first.items() if not ok]
        taught = (wrong + [i for i in range(len(ids)) if i not in wrong])[:TAUGHT]
        held = [i for i in range(len(ids)) if i not in taught]
        before = sum(first[i] for i in held)
        for i in taught:
            learning.record(
                session, kind="refile", subject={"entry_id": ids[i]}, from_value="Uncategorised",
                to_value=_tag_eval.NOTES[i]["category"], excerpt=_tag_eval.NOTES[i]["content"],
            )
        session.commit()
        second = _file(session, ids, held, client)
        after = sum(second[i] for i in held)
    pct_before, pct_after = 100 * before / len(held), 100 * after / len(held)
    print(f"\n  I7 real model: {len(wrong)} of {len(ids)} wrong first, taught {len(taught)}, held out {len(held)}: {before} right ({pct_before:.0f}%) -> {after} right ({pct_after:.0f}%)")
    assert pct_after - pct_before >= GATE_POINTS, (
        f"filing accuracy {pct_before:.0f}% before and {pct_after:.0f}% after {len(taught)} corrections, "
        f"a gain of {pct_after - pct_before:.0f} points where {GATE_POINTS} are wanted"
    )
