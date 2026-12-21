"""Saves in one sitting share a history row (L-general-2067): 30 PUTs in 3 s made 31 revisions."""


def test_a_burst_of_saves_keeps_the_version_before_the_burst(client):
    note = client.post("/entries", json={"content": "v0 start", "defer_filing": True}).json()["id"]
    for n in range(1, 11):
        saved = client.put(f"/entries/{note}", json={"content": f"v{n} text"})
        assert saved.status_code == 200
    body = client.get(f"/entries/{note}/history").json()
    rows = body if isinstance(body, list) else body.get("revisions", body.get("versions", []))
    assert len(rows) == 1
    assert "v0 start" in str(rows[0])
