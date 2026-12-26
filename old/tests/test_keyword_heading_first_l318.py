"""L-chat-318 (composer audit 2026-12-06, #2): a note with a heading named for the
subject leads the search, ahead of untitled notes whose first sentence starts alike,
whether the question is bare or a sentence."""

from __future__ import annotations

import pytest

from tessellate.entry import manager
from tessellate.search import search_manager


@pytest.mark.parametrize("query", ["mossy", "what do I know about mossy"])
def test_the_heading_note_leads_the_keyword_search(session, query):
    manager.create_entry(session, "# Mossy the moss monster\n\nMossy is a terrarium monster.", category_name="Pets")
    for text in ("Mossy looked brown today.", "Mossy grew a tuft.", "Mossy is greener again.", "Mossy needs misting.", "Mossy by the window.", "Mossy and the heater."):
        manager.create_entry(session, text, category_name="Pets")
    session.commit()
    found = search_manager.keyword_search(session, query, limit=1)
    assert found[0].content.startswith("# Mossy the moss monster"), [e.content[:20] for e in found]
