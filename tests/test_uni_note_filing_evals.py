"""L-chat-863 (INBOX 904 B32) on a real model: a study note is not filed under "About Tessellate".

The owner's note was filed under the seeded welcome notebook at 68%. This is
the seeded notebook through `janitor.categorise` with a served chat model, with
and without a notebook that fits. Needs `pytest -m evals` with
TESSELLATE_EVALS_URL and _MODEL.
"""

from __future__ import annotations

import os

import pytest

URL = os.environ.get("TESSELLATE_EVALS_URL", "").strip()
MODEL = os.environ.get("TESSELLATE_EVALS_MODEL", "").strip()
pytestmark = pytest.mark.skipif(not (URL and MODEL), reason="no real model: export TESSELLATE_EVALS_URL and _MODEL")

NOTE = "I need to lock in for work, I have two design final assignments due next friday"
EXTRA = {
    "none": {},
    "Work": {"Work": ["standup moved to 10am", "send the quarterly report to Sam"]},
}


@pytest.mark.evals
@pytest.mark.parametrize("extra", sorted(EXTRA))
def test_a_real_model_never_files_a_study_note_under_the_welcome_notebook(app_state, fake_embeddings, extra):
    from tessellate.ai import janitor
    from tessellate.ai.openai_client import OpenAICompatClient
    from tessellate.core import deps
    from tessellate.entry import manager
    from tessellate.entry.manager_wiki import seed_example_notes

    client = OpenAICompatClient(base_url=URL)
    if not client.is_running():
        pytest.fail(f"TESSELLATE_EVALS_URL is {URL} and nothing is answering there")
    deps.override_ai(ollama=client)
    config = deps.get_config()
    config.set_preference("llm_provider", "openai")
    config.set_preference("llm_base_url", URL)
    config.set_preference("chat_model", MODEL)
    with deps.get_db().session() as session:
        seed_example_notes(session)
        for name, notes in EXTRA[extra].items():
            for text in notes:
                manager.create_entry(session, text, category_name=name)
        session.commit()
        got = [janitor.categorise(session, NOTE, deps.get_embeddings(), deps.get_model_manager(), client) for _ in range(3)]
    print(f"\n  study-note filing with {extra}: {got}")
    assert all(cat.lower() != "about tessellate" for cat, _s, _m in got), got
