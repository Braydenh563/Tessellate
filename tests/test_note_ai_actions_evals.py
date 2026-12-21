"""L-chat-875 on a real model: Improve writing and Generate title, with a served chat model.

The no-model path is `tests/test_composer_ai_actions.py`. Here the model writes and the
floors are the ones a reader would hold it to: the rewrite keeps every fact (names,
numbers, days) and adds no preamble; a title is short, unquoted and about the note.
Needs `pytest -m evals` with TESSELLATE_EVALS_URL and _MODEL.
"""

from __future__ import annotations

import pytest

from tests.test_harness_evals import needs_a_model, notebook  # noqa: F401

DRAFTS = [
    ("the plumber Sam said he come on tuesday at 9 and it costs 120 pounds for the boiler", ("Sam", "120", "boiler")),
    ("meeting with Anika moved to friday, bring the Q3 budget and the 4 slides", ("Anika", "Q3", "4")),
    ("i think we shoud book the Snowdon walk for 14 June, start at 7am from Pen-y-Pass", ("Snowdon", "14", "Pen-y-Pass")),
]
PREAMBLES = ("here is", "here's", "sure", "rewritten", "improved version")


@pytest.mark.evals
@needs_a_model
def test_a_real_models_rewrite_keeps_the_facts_and_says_nothing_else(notebook):  # noqa: F811
    kept = 0
    for text, facts in DRAFTS:
        body = notebook.post("/entries/improve", json={"text": text, "mode": "rewrite"}).json()
        out = str(body.get("improved") or "")
        ok = all(f.lower() in out.lower() for f in facts) and not out.lower().startswith(PREAMBLES)
        kept += ok
        print(f"\n  rewrite by {body.get('by')}, ok: {ok}: {out}")
    print(f"\n  improve writing: {kept} of {len(DRAFTS)}")
    assert kept >= len(DRAFTS) - 1, kept


@pytest.mark.evals
@needs_a_model
def test_a_real_models_title_is_short_unquoted_and_about_the_note(notebook):  # noqa: F811
    from tessellate.core import deps
    from tessellate.entry import manager

    good = 0
    for text, _facts in DRAFTS:
        with deps.get_db().session() as session:
            entry = manager.create_entry(session, text)
            session.commit()
            entry_id = entry.id
        out = notebook.post(f"/entries/{entry_id}/generate-title")
        title = str(out.json().get("title") or "") if out.status_code == 200 else ""
        words = title.split()
        ok = 0 < len(words) <= 8 and not title.startswith(('"', "'")) and any(w.strip(",.:").lower() in text.lower() for w in words if len(w) >= 4)
        good += ok
        print(f"\n  title ({len(words)} words, ok: {ok}): {title}")
    print(f"\n  generate title: {good} of {len(DRAFTS)}")
    assert good >= len(DRAFTS) - 1, good
