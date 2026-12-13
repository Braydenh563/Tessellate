"""L-general-132: bidi controls never reach a one-line preview, title or snippet."""

import re

BIDI = re.compile("[‪-‮⁦-⁩]")


def test_timeline_and_search_labels_carry_no_bidi_controls(client):
    client.post("/entries", json={"content": "hello ‮world evil"})
    timeline = client.get("/timeline").text
    assert "world evil" in timeline and not BIDI.search(client.get("/timeline").json()["rows"][0]["preview"])
    hit = client.get("/search?q=hello").json()["hits"][0]
    assert not BIDI.search(hit["title"]) and not BIDI.search(hit["snippet"])
