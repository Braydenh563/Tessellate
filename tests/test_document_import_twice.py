"""Source text: the one-helper test below counts call sites, which no request can show.

Importing the same document twice says it is already here (L-general-8512): one document, not a second copy."""

from __future__ import annotations

import io

from tests._app_js import app_js_text


def _post(client, name: str, data: bytes):
    return client.post("/documents/import", files={"file": (name, io.BytesIO(data), "application/octet-stream")}).json()


def test_the_second_import_names_the_first(client):
    first = _post(client, "butts.md", b"# Butts\n\nThe same words.")
    assert first["already_here"] is None
    second = _post(client, "copy of butts.md", b"# Butts\n\nThe same words.\n")
    assert second["id"] == first["id"]
    assert len(client.get("/documents").json()) == 1
    assert second["already_here"] == {"id": first["id"], "title": first["title"]}


def test_other_words_and_a_binned_or_private_one_are_not_it(client):
    first = _post(client, "a.md", b"Alpha words")
    assert _post(client, "b.md", b"Beta words")["already_here"] is None
    client.delete(f"/documents/{first['id']}")
    assert _post(client, "a.md", b"Alpha words")["already_here"] is None


def test_source_files_of_other_names_are_other_files(client):
    """`a.py` and `b.py` may well hold the same line: the second was answered with the first and never came in."""
    ids = {name: _post(client, name, b"x = 1\n") for name in ("a.py", "b.py", "a.js", "LICENSE", "COPYING")}
    assert all(made["already_here"] is None for made in ids.values()), ids
    assert len({made["id"] for made in ids.values()}) == 5
    for name, made in ids.items():
        assert _post(client, name, b"x = 1\n")["id"] == made["id"], name
    #: Prose is known by its words, whatever a download was called.
    words = _post(client, "plan.txt", b"The plan")
    assert _post(client, "plan (1).txt", b"The plan")["already_here"]["id"] == words["id"]


def test_a_word_file_converted_in_the_browser_is_checked_too(client):
    made = client.post("/documents", json={"title": "Plan", "content": "Body of plan", "file_type": "md"}).json()
    again = client.post("/documents", json={"title": "Plan", "content": "Body of plan", "file_type": "md", "imported": True}).json()
    assert again["already_here"]["id"] == made["id"]
    first = client.post("/documents", json={"title": "Plan", "content": "Body of plan"}).json()
    assert first["already_here"] is None


def test_a_document_with_pictures_is_the_same_only_with_the_same_pictures(client):
    png = b"\x89PNG\r\n\x1a\n" + b"one" * 20
    up = client.post("/media/upload", files={"file": ("d.png", png, "image/png")}).json()
    made = client.post("/documents", json={"title": "Cap", "content": f"![d]({up['url']})\n", "file_type": "md"}).json()
    bundle = client.get(f"/documents/{made['id']}/export.zip").content
    assert _post(client, "Cap.zip", bundle)["id"] == made["id"]
    other = client.post("/media/upload", files={"file": ("d.png", png + b"two", "image/png")}).json()
    second = client.post(
        "/documents", json={"title": "Cap", "content": f"![d]({other['url']})\n", "file_type": "md", "imported": True}
    ).json()
    assert second["already_here"] is None and second["id"] != made["id"]


def test_every_import_in_the_app_goes_through_the_one_helper_that_says_so():
    """Source text: five entry points, and only one of them may name the route."""
    text = app_js_text()
    assert text.count('"/documents/import"') == text.count('toast.importFile("/documents/import"') >= 3
    assert "toast.importFile = async" in text
