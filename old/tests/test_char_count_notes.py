"""Characterisation of tool_read._count_notes (complexity seed L-world-class-916): the answer's shape and label for
the whole notebook, a category, a tag (exact, any case, never a substring), the untagged scope and the mixes."""

from __future__ import annotations

from tessellate.ai import tools


def _save(client, content, **extra):
    response = client.post("/entries", json={"content": content, **extra})
    assert response.status_code == 201, response.text
    return response.json()


def _count(session, **args):
    return tools.execute_tool(session, "count_notes", args)


def _book(client):
    _save(client, "milk and eggs", category="Shopping", tags=["Work", "list"])
    _save(client, "homework sheet", category="School", tags=["homework"])
    _save(client, "a scarecrow joke", category="Jokes")
    _save(client, "more milk", category="Shopping")


def test_the_whole_notebook_is_counted_by_category(ai_client, session):
    _book(ai_client)
    out = _count(session)
    assert out["total"] == 4 and out["by_category"] == {"Shopping": 2, "School": 1, "Jokes": 1}
    assert out["label"] == "ph:list-numbers Counted your notes"


def test_a_category_is_counted_and_named(ai_client, session):
    _book(ai_client)
    out = _count(session, category="Shopping")
    assert out == {"category": "Shopping", "count": 2, "label": "ph:list-numbers Counted notes in Shopping"}


def test_a_tag_matches_whole_tags_in_any_case_never_a_substring(ai_client, session):
    _book(ai_client)
    out = _count(session, tag="work")
    assert out == {"tag": "work", "category": None, "count": 1, "label": "ph:list-numbers Counted notes tagged #work"}
    assert _count(session, tag="Work", category="Shopping")["count"] == 1
    assert _count(session, tag="Work", category="Jokes")["count"] == 0


def test_the_untagged_scope_counts_and_says_so(ai_client, session):
    _book(ai_client)
    out = _count(session, untagged=True)
    assert out == {"category": None, "count": 2, "label": "ph:list-numbers Counted untagged notes"}
    out = _count(session, untagged=True, category="Shopping")
    assert out["count"] == 1 and out["category"] == "Shopping"
    assert out["label"] == "ph:list-numbers Counted untagged notes in Shopping"


def test_a_tag_with_a_scope_keeps_the_tag_answer(ai_client, session):
    _book(ai_client)
    out = _count(session, tag="work", untagged=True)
    assert out["tag"] == "work" and out["count"] == 0 and out["label"] == "ph:list-numbers Counted notes tagged #work"
