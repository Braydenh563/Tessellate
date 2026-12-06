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


def test_duplicate_scan_and_tidy_are_kept_until_a_note_changes(client, monkeypatch):
    from tessellate.entry import duplicates, tidy

    calls = {"dup": 0, "tidy": 0}
    real_dup, real_tidy = duplicates.find_duplicates, tidy.summary

    def dup(*a, **k):
        calls["dup"] += 1
        return real_dup(*a, **k)

    def summ(*a, **k):
        calls["tidy"] += 1
        return real_tidy(*a, **k)

    monkeypatch.setattr(duplicates, "find_duplicates", dup)
    monkeypatch.setattr(tidy, "summary", summ)
    client.post("/entries", json={"content": "Same words here twice"})
    client.get("/duplicates")
    client.get("/tidy")
    before = dict(calls)
    for _ in range(3):
        client.get("/duplicates")
    assert calls["dup"] == before["dup"]
    client.get("/tidy")  # the scan's job-run row is a write, so one fresh build
    before = dict(calls)
    for _ in range(3):
        client.get("/tidy")
    assert calls == before
    client.post("/entries", json={"content": "Another note"})
    client.get("/tidy")
    client.get("/duplicates")
    assert calls["dup"] > before["dup"] and calls["tidy"] > before["tidy"]
