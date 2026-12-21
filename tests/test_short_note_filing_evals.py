"""L-general-752 on a real model: "ai is cool" is never filed under Sketches.

The no-model path is pinned by `tests/test_short_note_filing_l_ui_71.py`; this
is the same notebook through `janitor.categorise` with a served chat model.
Needs `pytest -m evals` with TESSELLATE_EVALS_URL and _MODEL.
"""

from __future__ import annotations

import os

import pytest

from tests.test_short_note_filing_l_ui_71 import SKETCHES, WORK

URL = os.environ.get("TESSELLATE_EVALS_URL", "").strip()
MODEL = os.environ.get("TESSELLATE_EVALS_MODEL", "").strip()
pytestmark = pytest.mark.skipif(not (URL and MODEL), reason="no real model: export TESSELLATE_EVALS_URL and _MODEL")

NOTEBOOKS = {
    "AI": ["trying a local llama model for summaries", "embeddings make search smarter"],
    "Travel": ["train to Porto on monday", "book the hotel in Lisbon"],
}


@pytest.mark.evals
@pytest.mark.parametrize("extra", sorted(NOTEBOOKS))
def test_a_real_model_never_files_ai_is_cool_under_sketches(app_state, fake_embeddings, extra):
    from tessellate.ai import janitor
    from tessellate.ai.openai_client import OpenAICompatClient
    from tessellate.core import deps
    from tessellate.entry import manager

    client = OpenAICompatClient(base_url=URL)
    if not client.is_running():
        pytest.fail(f"TESSELLATE_EVALS_URL is {URL} and nothing is answering there")
    deps.override_ai(ollama=client)
    config = deps.get_config()
    config.set_preference("llm_provider", "openai")
    config.set_preference("llm_base_url", URL)
    config.set_preference("chat_model", MODEL)
    got = {}
    with deps.get_db().session() as session:
        for name, notes in {"Sketches": SKETCHES, "Work": WORK, extra: NOTEBOOKS[extra]}.items():
            for text in notes:
                manager.create_entry(session, text, category_name=name)
        session.commit()
        for text in ("ai is cool", "AI is cool", "i like ai"):
            cat, shown, method = janitor.categorise(session, text, deps.get_embeddings(), deps.get_model_manager(), client)
            got[text] = (cat, shown, method)
    print(f"\n  short-note filing with {extra}: {got}")
    assert all(cat.lower() != "sketches" for cat, _s, _m in got.values()), got
