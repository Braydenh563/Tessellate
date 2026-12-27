"""Added citation styles: the .csl files the notebook keeps (`/citation-styles`).

The file is someone else's, so it is read by the one XML door and held to what a style is.
The fixture styles are written here, none is copied from the CSL repository.
"""

from __future__ import annotations

import io
import zipfile

import pytest

NS = "http://purl.org/net/xbiblio/csl"


def csl(title="Plain Test Style", cls="in-text", extra="", citation="<citation><layout><text variable='title'/></layout></citation>"):
    return (
        f'<?xml version="1.0" encoding="utf-8"?>\n<style xmlns="{NS}" class="{cls}" version="1.0">'
        f"<info><title>{title}</title><id>http://example.org/x</id>{extra}<updated>2026-01-01T00:00:00+00:00</updated></info>"
        f"{citation}</style>"
    )


def add(client, text):
    return client.post("/citation-styles", json={"csl": text})


def test_a_style_is_kept_listed_and_removed(client):
    made = add(client, csl())
    assert made.status_code == 200, made.text
    assert made.json() == {**made.json(), "slug": "plain-test-style", "title": "Plain Test Style", "note": False, "already": False}
    listed = client.get("/citation-styles").json()
    assert [(one["slug"], one["title"]) for one in listed] == [("plain-test-style", "Plain Test Style")]
    assert "csl" not in listed[0]
    one = client.get("/citation-styles/plain-test-style").json()
    assert one["csl"] == csl() and one["used_by"] == 0
    response = client.delete("/citation-styles/plain-test-style")
    assert response.status_code == 204
    response = client.get("/citation-styles")
    assert response.json() == []
    response = client.get("/citation-styles/plain-test-style")
    assert response.status_code == 404
    response = client.delete("/citation-styles/plain-test-style")
    assert response.status_code == 404


def test_the_same_file_twice_is_one_style(client):
    add(client, csl())
    again = add(client, csl())
    assert again.status_code == 200 and again.json()["already"] is True
    response = client.get("/citation-styles")
    assert len(response.json()) == 1


def test_a_slug_that_meets_a_built_in_or_another_style_gets_a_number(client):
    assert add(client, csl("APA")).json()["slug"] == "apa-2"
    assert add(client, csl("MLA", extra="<summary>a</summary>")).json()["slug"] == "mla-2"
    assert add(client, csl("Same Name")).json()["slug"] == "same-name"
    assert add(client, csl("Same  Name!", extra="<summary>b</summary>")).json()["slug"] == "same-name-2"
    long = add(client, csl("Émile's " + "very long title " * 9)).json()["slug"]
    assert len(long) <= 40 and long.startswith("emile-s-very-long") and not long.endswith("-")


def test_used_by_counts_the_documents_that_ask_for_it(client):
    add(client, csl())
    for body in ("---\ncitations: plain-test-style\n---\nx [@a]\n", "---\ncitations: apa\n---\ny\n"):
        response = client.post("/documents", json={"title": "d", "content": body})
        assert response.status_code in (200, 201)
    response = client.get("/citation-styles/plain-test-style")
    assert response.json()["used_by"] == 1


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("", "no style"),
        ("hello, not XML", "isn't valid"),
        ("<feed xmlns='http://www.w3.org/2005/Atom'/>", "no style"),
        (f"<style xmlns='{NS}'><info><title>T</title></info></style>", "no style"),
        ("<style><info><title>T</title></info><citation><layout/></citation></style>", "no style"),
        ("<!DOCTYPE style [<!ENTITY a 'b'>]>" + csl()[40:], "document type"),
        (csl("Big") + "<!--" + "x" * 1_100_000 + "-->", "1 MB"),
        (csl("Short form", extra='<link rel="independent-parent" href="http://www.zotero.org/styles/apa"/>', citation=""), "“apa”"),
    ],
    ids=["empty", "not-xml", "atom", "no-citation", "no-namespace", "doctype", "too-large", "dependent"],
)
def test_a_file_that_is_not_a_whole_style_is_refused_in_a_sentence(client, text, says):
    response = add(client, text)
    assert response.status_code == 422, response.text
    assert says in response.json()["detail"]
    response = client.get("/citation-styles")
    assert response.json() == []


def test_a_note_style_is_kept_and_marked(client):
    assert add(client, csl("Footnoted", cls="note")).json()["note"] is True


def test_the_routes_are_behind_the_lock(client):
    client.post("/auth/setup", json={"password": "testpassword123"})
    client.post("/auth/lock")
    client.headers.pop("Authorization", None)
    client.cookies.clear()
    for response in (client.get("/citation-styles"), add(client, csl()), client.delete("/citation-styles/x")):
        assert response.status_code == 401, response.text


def test_a_backup_holds_the_styles_and_a_restore_brings_one_back(client):
    add(client, csl())
    name = client.post("/backups").json()["name"]
    client.delete("/citation-styles/plain-test-style")
    response = client.post("/backups/restore", json={"name": name})
    assert response.status_code == 200
    response = client.get("/citation-styles/plain-test-style")
    assert response.json()["csl"] == csl()


DOC = """---
citations: plain-test-style
---
# Notes

One 😀 [@smith, p. 4] and [@okri].

[@smith]: Smith, Jane (2020). "On tiling". Penguin.
[@okri]: Okri, Ben (2015). "One life". Penguin.
"""


def _wording(source=DOC, **more):
    def at(said):
        return len(source[: source.index(said)].encode("utf-16-le")) // 2

    marks = [[at(said), at(said) + len(said), words] for said, words in (("[@smith, p. 4]", "[1, p. 4]"), ("[@okri]", "[2]"))]
    return {"source": source, "marks": marks, "entries": ["[1] J. Smith.", "[2] B. Okri."], "heading": "References", **more}


def _document(client, content=DOC):
    add(client, csl())
    return client.post("/documents", json={"title": "Cited", "content": content}).json()["id"]


def test_a_file_in_an_added_style_carries_the_wording_the_page_sent(client):
    made = _document(client)
    for kind in ("md", "txt"):
        response = client.post(f"/documents/{made}/export.{kind}", json=_wording())
        assert response.status_code == 200, response.text
        text = response.text
        assert "One 😀 [1, p. 4] and [2]." in text and "[1] J. Smith." in text and "References" in text
        assert "[@" not in text and "citations:" not in text
    plain = client.get(f"/documents/{made}/export.md").text
    assert "[@smith, p. 4]" in plain and "citations: plain-test-style" in plain and "## References" not in plain


def test_the_zip_keeps_the_document_as_written_beside_the_worded_one(client):
    made = _document(client)
    data = client.post(f"/documents/{made}/export.zip", json=_wording()).content
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = {name: archive.read(name).decode() for name in archive.namelist()}
    assert "One 😀 [1, p. 4] and [2]." in files["Cited.md"]
    assert any("[@smith, p. 4]" in text for name, text in files.items() if name != "Cited.md")


def test_footnote_wording_is_written_as_notes(client):
    made = _document(client)
    body = _wording(notes=["Smith, On tiling, 4.", "Okri."], entries=[])
    body["marks"][0][2], body["marks"][1][2] = "[^csl-1]", "[^csl-2]"
    text = client.post(f"/documents/{made}/export.md", json=body).text
    assert "[^csl-1]: Smith, On tiling, 4." in text and "## " not in text


def test_wording_that_does_not_match_the_document_is_refused(client):
    made = _document(client)
    changed = client.post(f"/documents/{made}/export.md", json=_wording(DOC.replace("One", "Two")))
    assert changed.status_code == 409 and "changed" in changed.json()["detail"]
    for marks in ([[0, 3, "x"]], [[50, 10, "x"]], [[0, 10**9, "x"]]):
        response = client.post(f"/documents/{made}/export.md", json=_wording(marks=marks))
        assert response.status_code == 422, (marks, response.text)


def test_wording_is_not_used_for_a_built_in_style(client):
    made = _document(client, DOC.replace("plain-test-style", "apa"))
    text = client.post(f"/documents/{made}/export.md", json=_wording(DOC.replace("plain-test-style", "apa"))).text
    assert "(Smith, 2020, p. 4)" in text and "[1, p. 4]" not in text


def test_a_list_of_chosen_sources_is_the_pages_wording_and_never_dropped(client):
    """The server cannot write an added style: without the wording the line stays as it was typed, not an empty place."""
    source = DOC.replace("One", "[Bibliography: smith]\n\nOne", 1)
    made = _document(client, source)
    assert "[Bibliography: smith]" in client.get(f"/documents/{made}/export.md").text
    body = _wording(source, lists=[["J. Smith, chosen."]])
    text = client.post(f"/documents/{made}/export.md", json=body).text
    assert "- J. Smith, chosen." in text and "[Bibliography" not in text and "One 😀 [1, p. 4] and [2]." in text
