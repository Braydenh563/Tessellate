"""Deep audit 2026-12-21: N-5 (a binned neighbour shows no link chip) and N-9 (an empty file is not attached)."""


def _note(client, text):
    return client.post("/entries", json={"content": text}).json()


def test_a_binned_neighbour_leaves_the_link_list(client):
    a, b = _note(client, "first note"), _note(client, "second note")
    client.post(f"/entries/{a['id']}/links", json={"target_id": b["id"]})
    assert len(client.get(f"/entries/{a['id']}").json()["links"]) == 1
    binned = client.delete(f"/entries/{b['id']}")
    assert binned.status_code in (200, 204)
    assert client.get(f"/entries/{a['id']}").json()["links"] == []
    listed = next(e for e in client.get("/entries").json() if e["id"] == a["id"])
    assert listed["links"] == []
    restored = client.post(f"/entries/{b['id']}/restore")
    assert restored.status_code == 200
    assert len(client.get(f"/entries/{a['id']}").json()["links"]) == 1


def test_an_empty_file_is_refused(client):
    a = _note(client, "a note")
    r = client.post(f"/entries/{a['id']}/files", files={"file": ("empty.txt", b"", "text/plain")})
    assert r.status_code == 422 and "empty" in r.json()["detail"]
    assert client.get(f"/entries/{a['id']}").json()["attachments"] == []
