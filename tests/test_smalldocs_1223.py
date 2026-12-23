"""w-smalldocs-1223: small faults in documents, the answer foot, prints and connections."""

from __future__ import annotations


def test_a_new_documents_first_save_keeps_no_empty_version(client):
    """L-ui-modernisation-3082: Restore of an empty version blanks the page."""
    made = client.post("/documents", json={"title": "T", "content": ""}).json()
    client.put(f"/documents/{made['id']}", json={"content": "Milk and eggs"})
    assert client.get(f"/documents/{made['id']}/revisions").json() == []
