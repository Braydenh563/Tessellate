"""`NOT word`, `OR` and `|` in the search box (L-general-2064)."""
from tessellate.search import query


def test_not_is_an_exclusion():
    asked = query.understand("garden NOT trip")
    assert asked.excluded == ["trip"] and "NOT" not in asked.subject and "trip" not in asked.subject


def test_or_and_pipe_mean_any_word():
    for text in ("garden OR trip", "garden | trip"):
        asked = query.understand(text)
        assert asked.any_word
        assert "OR" not in asked.subject and "|" not in asked.subject


def test_lowercase_words_stay_words():
    asked = query.understand("to be or not to be")
    assert not asked.any_word and not asked.excluded


def _ids(client, q):
    found = client.get("/search", params={"q": q, "kind": "note"}).json()
    return {hit["id"] for hit in found["hits"]}


def _note(client, content):
    return client.post("/entries", json={"content": content, "defer_filing": True}).json()["id"]


def test_search_honours_not_or_and_pipe(client):
    garden = _note(client, "garden soil and compost")
    trip = _note(client, "trip to the coast")
    both = _note(client, "garden trip planning")
    assert _ids(client, "garden NOT trip") == {garden}
    assert _ids(client, "garden OR trip") == {garden, trip, both}
    assert _ids(client, "garden | trip") == {garden, trip, both}
