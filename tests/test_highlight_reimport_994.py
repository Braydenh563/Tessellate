"""L-general-994: a Readwise or Kindle re-import adds new highlights only and keeps
edits; a highlight already imported is skipped (the owner, 2026-12-20)."""

from __future__ import annotations

READWISE = (
    "Highlight,Book Title,Book Author,Note,Location,Highlighted at\n"
    '"The sea is wide.",Moby,H. Melville,"my aside",12,2024-03-01 10:00:00\n'
    '"Call me Ishmael.",Moby,H. Melville,,3,2024-03-02 09:30:00\n'
)
KINDLE = (
    "Moby (H. Melville)\n- Your Highlight on page 5 | Location 100-101 | Added on Monday, 4 March 2024 10:00:00 AM\n\n"
    "The sea is wide.\n==========\n"
    "Moby (H. Melville)\n- Your Bookmark on page 9 | Location 200 | Added on Monday, 4 March 2024 10:05:00 AM\n\n\n==========\n"
    "Emma (Jane Austen)\n- Your Highlight on page 1 | Location 5 | Added on Tuesday, 5 March 2024 8:00:00 AM\n\n"
    "Emma Woodhouse, handsome, clever, and rich.\n==========\n"
)


def _post(client, source: str, name: str, text: str) -> dict:
    got = client.post(f"/import/app?source={source}", files=[("files", (name, text.encode(), "text/plain"))])
    assert got.status_code == 201, got.text
    return got.json()


def _notes(client) -> list[dict]:
    return client.get("/entries").json()


def test_readwise_reimport_adds_only_new_highlights_and_keeps_edits(client):
    first = _post(client, "readwise", "readwise.csv", READWISE)
    assert first["imported"] == 2
    mine = next(n for n in _notes(client) if "sea is wide" in n["content"])
    assert "my aside" in mine["content"] and "From Moby by H. Melville" in mine["content"]
    client.put(f"/entries/{mine['id']}", json={"content": "The sea is wide. EDITED BY ME"})
    grown = READWISE + '"Whiteness of the whale.",Moby,H. Melville,,40,2024-03-03 11:00:00\n'
    again = _post(client, "readwise", "readwise.csv", grown)
    assert again["imported"] == 1 and again["already"] == 2
    contents = [n["content"] for n in _notes(client)]
    assert len(contents) == 3
    assert any("EDITED BY ME" in c for c in contents)
    assert sum("sea is wide" in c for c in contents) == 1


def test_kindle_clippings_import_highlights_not_bookmarks_and_skip_repeats(client):
    first = _post(client, "kindle", "My Clippings.txt", KINDLE)
    assert first["imported"] == 2
    again = _post(client, "kindle", "My Clippings.txt", KINDLE + (
        "Emma (Jane Austen)\n- Your Highlight on page 2 | Location 9 | Added on Tuesday, 5 March 2024 9:00:00 AM\n\n"
        "A new passage.\n==========\n"))
    assert again["imported"] == 1 and again["already"] == 2
    assert not [n for n in _notes(client) if "Bookmark" in n["content"]]
