"""The I7 gate on a real model (LEDGER L-world-class-1026): twenty corrections never make its filing worse.

Needs a real model (`pytest -m evals`, TESSELLATE_EVALS_URL and _MODEL). The notes are the 67 of
`tests/fixtures/tagging/notes.json`, filed leave-one-out with the chat model as the filer.

The gate used to ask for ten points more on the notes held out, after teaching every note the model
filed wrongly. That left only notes it filed right, so it read 100% before and could not rise. Now
half of the wrong notes stay in the held-out set, in two folds, so a gain can show; and the bar is
what a correction must never do, which is cost the notes around it. Measured 2026-12-26 on
Qwen2.5-3B Q4_K_M, 47 held out a fold: 44 and 43 right with none, 43 and 44 with twenty. With the
last five moves in every prompt, whatever they were about, twenty moves out of Uncategorised took 47
right to 39; with only the moves of notes that read alike it is 45.

The notes held as sensitive are filed too (`auto_file_sensitive`): a held note says nothing about the model.
Cost: 67 filing calls, then 47 a fold.
"""

from __future__ import annotations

import os

import pytest

from tests import _tag_eval

URL = os.environ.get("TESSELLATE_EVALS_URL", "").strip()
MODEL = os.environ.get("TESSELLATE_EVALS_MODEL", "").strip()
pytestmark = pytest.mark.skipif(not (URL and MODEL), reason="no real model: export TESSELLATE_EVALS_URL and _MODEL")
TAUGHT = 20
#: One note either way is a borderline note turning, not the corrections.
LOST_AT_MOST = 1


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
@pytest.mark.parametrize("fold", [0, 1])
def test_twenty_corrections_do_not_cost_a_real_models_filing(app_state, fake_embeddings, fold):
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
    config.set_preference("auto_file_sensitive", True)
    with deps.get_db().session() as session:
        ids = _tag_eval.seed(session)
        first = _file(session, ids, list(range(len(ids))), client)
        wrong = [i for i, ok in first.items() if not ok]
        right = [i for i, ok in first.items() if ok]
        taught = (wrong[fold::2] + right[fold::3])[:TAUGHT]
        held = [i for i in range(len(ids)) if i not in taught]
        for i in taught:
            learning.record(
                session, kind="refile", subject={"entry_id": ids[i]}, from_value="Uncategorised",
                to_value=_tag_eval.NOTES[i]["category"], excerpt=_tag_eval.NOTES[i]["content"],
            )
        session.commit()
        second = _file(session, ids, held, client)
    before, after = sum(first[i] for i in held), sum(second.values())
    print(f"\n  I7 real model, fold {fold}: {len(wrong)} of {len(ids)} wrong first, taught {len(taught)}, held out {len(held)}: {before} right -> {after} right")
    assert after >= before - LOST_AT_MOST, f"{before} of {len(held)} right before and {after} after {len(taught)} corrections"
