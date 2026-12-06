"""`GET /entries/{id}` caps `links` at 100 and says how many exist (L-general-120)."""

from __future__ import annotations


def test_a_heavily_linked_note_lists_a_hundred_links(client):
    hub = client.post("/entries", json={"content": "Hub note"}).json()["id"]
    for i in range(105):
        other = client.post("/entries", json={"content": f"Spoke note {i}"}).json()["id"]
        client.post(f"/entries/{other}/links", json={"target_id": hub})
    body = client.get(f"/entries/{hub}").json()
    assert len(body["links"]) == 100
    assert body["links_total"] == 105


def test_help_topics_answer_304_to_the_same_tag(client):
    first = client.get("/help/topics")
    assert first.status_code == 200 and first.json()["groups"]
    again = client.get("/help/topics", headers={"If-None-Match": first.headers["etag"]})
    assert again.status_code == 304
