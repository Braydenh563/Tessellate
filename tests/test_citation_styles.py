"""Added citation styles: the .csl files the notebook keeps (`/citation-styles`).

The file is someone else's, so it is read by the one XML door and held to what a style is.
The fixture styles are written here, none is copied from the CSL repository.
"""

from __future__ import annotations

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
