"""Deep audit 2026-12-21 N-6: a kind written "SUPPORTS " was stored untyped; a real typo still costs only the label."""


def _two(client):
    a = client.post("/entries", json={"content": "first note"}).json()
    b = client.post("/entries", json={"content": "second note"}).json()
    return a, b


def test_case_and_spaces_are_normalised(client):
    a, b = _two(client)
    r = client.post(f"/entries/{a['id']}/links", json={"target_id": b["id"], "link_type": " SUPPORTS "})
    assert r.status_code == 200
    assert r.json()["links"][0]["link_type"] == "supports"


def test_a_typo_is_still_a_plain_link(client):
    a, b = _two(client)
    r = client.post(f"/entries/{a['id']}/links", json={"target_id": b["id"], "link_type": "bogus"})
    assert r.status_code == 200 and r.json()["links"][0]["link_type"] is None
