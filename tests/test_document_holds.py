"""L-timeline-9200: a document of only a picture or a table says what it holds, as a note's row does."""

from __future__ import annotations

PICTURE = "# Shot\n\n![](/media/abc.png)\n"
TABLE = "|  |  |\n|---|---|\n|  |  |\n"


def test_every_document_list_says_what_a_wordless_document_holds(client):
    made = {}
    for title, body in (("Shot", PICTURE), ("Grid", TABLE), ("Prose", "Some words here.\n\n![](/media/abc.png)")):
        answer = client.post("/documents", json={"title": title, "content": body})
        assert answer.status_code == 201, answer.text
        made[title] = answer.json()["id"]
    want = {"Shot": "1 picture", "Grid": "A table", "Prose": None}

    listed = client.get("/documents").json()
    assert {d["title"]: d.get("holds") for d in listed} == want
    assert {d["title"]: d["preview"] for d in listed if d.get("holds")} == {"Shot": "1 picture", "Grid": "A table"}
    feed = client.get("/timeline", params={"kind": "document"}).json()
    assert {r["title"]: r.get("holds") for r in feed["rows"]} == want
    library = client.get("/library").json()
    items = library["items"] if isinstance(library, dict) else library
    assert {i["title"]: i.get("holds") for i in items if i["kind"] == "document"} == want
