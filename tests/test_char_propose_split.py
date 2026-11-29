"""Characterisation of routes_categories.propose_split (complexity seed L-world-class-916):
the tag grouping (most shared tag, tie order, minimum size), the leftover count and the two bases."""

from __future__ import annotations

from tessellate.api import routes_categories


def _filed(client, notes):
    """Notes as (text, tags) in one category; returns the category id and the note ids by text."""
    ids = {}
    for text, tags in notes:
        entry = client.post("/entries", json={"content": text}).json()
        client.put(f"/entries/{entry['id']}", json={"category": "Admin", "tags": tags})
        ids[text] = entry["id"]
    category = next(c for c in client.get("/categories").json() if c["name"] == "Admin")
    return category["id"], ids


def _propose(client, category, **params):
    return client.post(f"/categories/{category}/split/propose", params=params).json()


def test_a_note_goes_to_its_most_shared_tag(client):
    notes = [("a", ["big", "small"]), ("b", ["big"]), ("c", ["big"]), ("d", ["small"]), ("e", [])]
    category, ids = _filed(client, notes)
    got = _propose(client, category)
    assert got["groups"] == [{"name": "big", "entry_ids": [ids["a"], ids["b"], ids["c"]]}]
    assert got["rest"] == 2 and got["basis"] == "tags" and got["from"] == "Admin"


def test_equal_counts_break_to_the_later_tag_name(client):
    category, ids = _filed(client, [("a", ["x", "y"]), ("b", ["x", "y"]), ("c", ["z"])])
    got = _propose(client, category)
    assert got["groups"] == [{"name": "y", "entry_ids": [ids["a"], ids["b"]]}]


def test_a_tag_every_note_has_is_no_group(client):
    category, ids = _filed(client, [("a", ["all"]), ("b", ["all"]), ("c", ["all"])])
    got = _propose(client, category)
    assert got["groups"] == [] and got["rest"] == 3


def test_tags_are_compared_lowercase_and_a_single_note_tag_is_no_group(client):
    category, ids = _filed(client, [("a", ["Money"]), ("b", ["money"]), ("c", ["solo"]), ("d", [])])
    got = _propose(client, category)
    assert got["groups"] == [{"name": "money", "entry_ids": [ids["a"], ids["b"]]}] and got["rest"] == 2


def test_a_group_shrunk_below_two_by_stronger_tags_is_dropped(client):
    notes = [("a", ["big", "pair"]), ("b", ["big", "pair"]), ("c", ["big", "pair"]), ("d", ["pair"]), ("e", ["x"])]
    category, ids = _filed(client, notes)
    got = _propose(client, category)
    assert [g["name"] for g in got["groups"]] == ["pair"] and len(got["groups"][0]["entry_ids"]) == 4


def test_groups_are_largest_first_then_by_name(client):
    notes = [("a", ["bb"]), ("b", ["bb"]), ("c", ["aa"]), ("d", ["aa"]), ("e", ["cc"]), ("f", ["cc"]), ("g", ["cc"]), ("h", [])]
    category, _ = _filed(client, notes)
    got = _propose(client, category)
    assert [g["name"] for g in got["groups"]] == ["cc", "aa", "bb"] and got["rest"] == 1


def test_asking_for_ai_with_no_model_falls_back_and_says_so(client, monkeypatch):
    monkeypatch.setattr(routes_categories, "_ai_groups", lambda source, entries: None)
    category, ids = _filed(client, [("a", ["t"]), ("b", ["t"]), ("c", [])])
    got = _propose(client, category, ai="true")
    assert got["basis"] == "tags" and got["ai_unavailable"] is True and got["rest"] == 1
    assert _propose(client, category)["ai_unavailable"] is False


def test_an_ai_split_is_returned_as_given_with_the_notes_left_over(client, monkeypatch):
    category, ids = _filed(client, [("a", []), ("b", []), ("c", []), ("d", [])])
    groups = [{"name": "Pair", "entry_ids": [ids["a"], ids["b"]]}]
    monkeypatch.setattr(routes_categories, "_ai_groups", lambda source, entries: groups)
    assert _propose(client, category, ai="true") == {"from": "Admin", "groups": groups, "rest": 2, "basis": "ai"}


def test_an_empty_category_proposes_nothing(client):
    client.post("/categories", json={"name": "Empty"})
    made = next(c for c in client.get("/categories").json() if c["name"] == "Empty")
    got = _propose(client, made["id"])
    assert got["groups"] == [] and got["rest"] == 0 and got["basis"] == "tags"
