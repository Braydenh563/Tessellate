"""L-chat-351: a note saved from an answer is not read back as evidence.

"Save this answer as a draft note" writes the question and answer into a draft
tagged `chat`; the next regenerate found it and counted it as a source (seven
notes became nine, quoting the question). While it stays a draft it is left out
of retrieval; publishing it makes it an ordinary note.
"""

from __future__ import annotations

from tessellate.core.database import Entry
from tessellate.search import search_manager


def _saved(client, content, draft=True):
    return client.post("/entries", json={"content": content, "tags": ["chat"], "is_draft": draft, "defer_filing": True}).json()["id"]


def test_a_saved_answer_draft_is_left_out_of_retrieval(ai_client, session, fake_embeddings):
    ai_client.post("/entries", json={"content": "Misted the mossy terrarium on Sunday"})
    saved = _saved(ai_client, "what do I know about mossy?\n\nMossy was misted on Sunday, mossy mossy.")
    found, _mode = search_manager.retrieve(session, "what do I know about mossy", fake_embeddings, expand_graph=False)
    ids = {e.id for e in found}
    assert saved not in ids and ids


def test_a_published_saved_answer_is_an_ordinary_note(ai_client, session, fake_embeddings):
    saved = _saved(ai_client, "Mossy was misted on Sunday, mossy mossy.", draft=False)
    found, _mode = search_manager.retrieve(session, "mossy", fake_embeddings, expand_graph=False)
    assert saved in {e.id for e in found}
