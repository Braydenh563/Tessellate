"""L-general-2068 and L-general-2069 (audit N-11, N-16): a request naming something the route does not take is refused, not ignored."""

from __future__ import annotations


def test_the_notes_list_refuses_a_query_parameter_it_does_not_have(client):
    client.post("/entries", json={"content": "a live note", "defer_filing": True})
    # `bin=1` read as "the bin" and returned every live note; the real parameter is `deleted=true`.
    refused = client.get("/entries?bin=1")
    assert refused.status_code == 422
    assert "bin" in refused.json()["detail"] and "deleted" in refused.json()["detail"]


def test_the_notes_list_still_takes_every_parameter_it_has(client):
    for query in ("limit=5&offset=0", "deleted=true", "archived=true", "boards=include&preview=100", "ids=1,2", "q=x&semantic=false", "after="):
        listed = client.get(f"/entries?{query}")
        assert listed.status_code == 200, query


def test_a_save_that_names_a_field_it_cannot_write_is_refused(client):
    made = client.post("/entries", json={"content": "keep", "defer_filing": True}).json()
    refused = client.put(f"/entries/{made['id']}", json={"properties": {"Mood": ["fine"]}})
    assert refused.status_code == 422
    kept = client.get(f"/entries/{made['id']}").json()
    assert kept["content"] == "keep"
