"""Deep audit of the notes tab, server half (L-general-481 to 484)."""

from __future__ import annotations

from tessellate.core import vault


def test_two_notes_with_one_title_are_not_mentions_of_each_other(client):
    """L-general-481: a title naming itself was counted as a mention."""
    first = client.post("/entries", json={"content": "Glaze recipes\nfirst body"}).json()
    client.post("/entries", json={"content": "Glaze recipes\nsecond body"})
    found = client.get(f"/entries/{first['id']}/connections").json()
    assert [row for row in found["incoming"] if row.get("reason") == "Mentions it"] == []


def test_a_note_that_names_another_in_its_body_still_mentions_it(client):
    first = client.post("/entries", json={"content": "Glaze recipes\nfirst body"}).json()
    client.post("/entries", json={"content": "Kiln log\nI tried the Glaze recipes again"})
    found = client.get(f"/entries/{first['id']}/connections").json()
    assert len([row for row in found["incoming"] if row.get("reason") == "Mentions it"]) == 1


def test_the_unlinked_mention_list_skips_a_same_titled_note(client):
    first = client.post("/entries", json={"content": "Glaze recipes\nfirst body"}).json()
    client.post("/entries", json={"content": "Glaze recipes\nsecond body"})
    assert client.get(f"/entries/{first['id']}/backlinks").json()["mentions"] == []


def test_opening_a_private_note_again_does_not_add_a_decrypted_row(client, session):
    """L-general-482: three opens wrote three History rows."""
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    try:
        note = client.post("/entries", json={"content": "the spare key"}).json()
        client.post(f"/entries/{note['id']}/privacy", json={"private": True})
        for _ in range(3):
            client.get(f"/entries/{note['id']}")
        rows = client.get("/audit?entity_type=entry&limit=200").json()
        assert len([r for r in rows if r["action"] == "decrypted" and r["entity_id"] == note["id"]]) == 1
    finally:
        vault.close()


def test_an_event_detail_is_capped_where_it_is_written(client):
    """L-general-483: a 5,000 character category name kept whole in History."""
    note = client.post("/entries", json={"content": "x"}).json()
    client.put(f"/entries/{note['id']}", json={"content": "x", "category": "y" * 5000})
    rows = client.get("/audit?limit=50").json()
    assert max(len(r.get("detail") or "") for r in rows) <= 500
    assert note["id"]


def test_the_built_in_category_cannot_be_renamed(client):
    """L-general-484: renaming Uncategorised made a second one appear."""
    client.post("/entries", json={"content": "a note"})
    cats = {c["name"]: c for c in client.get("/categories").json()}
    response = client.put(f"/categories/{cats['Uncategorised']['id']}", json={"name": "Misc"})
    assert response.status_code == 400


def test_a_hashtag_in_the_search_box_is_the_tag_the_notes_filter_reads(client):
    """L-general-480: `#pottery` was a tag in the filter and a word in /search."""
    from tessellate.search import query

    assert query.understand("#pottery").filters["tag"] == ["pottery"]
    assert query.understand("pick #1 first").filters["tag"] == []
    tagged = client.post("/entries", json={"content": "wheel day", "tags": ["pottery"]}).json()
    client.post("/entries", json={"content": "I love pottery as a word"})
    ids = [hit["id"] for hit in client.get("/search", params={"q": "#pottery"}).json()["hits"]]
    assert ids == [tagged["id"]]


def test_deleting_a_tag_leaves_the_inline_words_and_the_tag_does_not_return(client):
    """L-general-490: inline `#tag` is read once when a note is created; a
    later tag delete or edit never rewrites the person's words or re-adds it."""
    note = client.post("/entries", json={"content": "a #inlinetag note", "inline_tags": True}).json()
    assert note["tags"] == ["inlinetag"]
    client.post("/tags/delete", json={"name": "inlinetag"})
    kept = client.get(f"/entries/{note['id']}").json()
    assert "#inlinetag" in kept["content"] and kept["tags"] == []
    edited = client.put(f"/entries/{note['id']}", json={"content": kept["content"] + " more"}).json()
    assert edited["tags"] == []


def test_a_filter_alone_lists_every_match_past_the_candidate_depth(client):
    """L-general-462: `space:` / `is:` with no word stopped at 200 hits."""
    for n in range(230):
        client.post("/entries", json={"content": f"plain note number {n}"})
    page = 1
    seen = 0
    while page <= 6:
        got = client.get("/search", params={"q": "kind:note", "limit": 50, "page": page}).json()
        seen += len(got["hits"])
        if not got.get("more"):
            break
        page += 1
    assert seen >= 230
