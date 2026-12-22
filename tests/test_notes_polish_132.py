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


def test_a_short_first_line_names_the_file_and_is_not_made_a_heading(client):
    #: L-general-617 moved the intent: a derived title is a filename, and the note's own words already start with it,
    #: so the export is the note as written, not "# Buy milk" over a repeat.
    made = client.post("/entries", json={"content": "Buy milk\nand eggs too"}).json()
    response = client.get(f"/entries/{made['id']}/export.md")
    #: The front matter above them is the export's metadata (audit a1), not a heading.
    assert response.text.split("---\n\n", 1)[1] == "Buy milk\nand eggs too\n" and "Buy-milk" in response.headers["content-disposition"].replace(" ", "-")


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
