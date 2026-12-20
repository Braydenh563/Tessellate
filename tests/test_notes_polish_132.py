"""L-general-132: NUL refused, a title-less note exports its text once."""


def test_a_null_character_is_refused_on_create_and_edit(client):
    response = client.post("/entries", json={"content": "a\x00b"})
    assert response.status_code == 422
    made = client.post("/entries", json={"content": "fine note"}).json()
    response = client.put(f"/entries/{made['id']}", json={"content": "x\x00y"})
    assert response.status_code == 422


def test_a_title_less_note_exports_its_first_line_once(client):
    made = client.post("/entries", json={"content": "just a plain line of text\nand a second line"}).json()
    body = client.get(f"/entries/{made['id']}/export.md").text
    assert body.count("just a plain line of text") == 1


def test_a_short_first_line_is_exported_once_with_no_heading_added(client):
    # L-general-617 moved the intent from "synthesise a heading" to "the note's own words start with it":
    # the first line is still said once (this test's L-general-132 rule), but no `# ` line is invented.
    made = client.post("/entries", json={"content": "Buy milk\nand eggs too"}).json()
    assert client.get(f"/entries/{made['id']}/export.md").text == "Buy milk\nand eggs too"


def test_search_with_no_hits_counts_zero_per_kind(client):
    client.post("/entries", json={"content": "something about gardens"})
    body = client.get("/search", params={"q": "zzqxjv nonexistent"}).json()
    assert not body["hits"]
    assert body["found"] and set(body["found"].values()) == {0}
    assert sum(body["counts"].values()) > 0


def test_an_unknown_title_field_is_answered(client):
    response = client.post("/entries", json={"content": "body", "title": "Mine"})
    assert response.status_code == 422
    assert "first line" in response.json()["detail"]


def test_a_long_tag_is_cut_and_said(client):
    response = client.post("/entries", json={"content": "tagged note", "tags": ["x" * 80]})
    assert response.status_code == 201
    assert "shortened" in response.headers["X-Tessellate-Notice"]
    assert max(len(t) for t in response.json()["tags"]) == 60
    plain = client.post("/entries", json={"content": "plain", "tags": ["ok"]})
    assert "X-Tessellate-Notice" not in plain.headers
