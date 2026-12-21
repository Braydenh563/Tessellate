"""Source text: the Notes filter is client JS, so its word table is read from source to keep the two parsers in step.

L-general-2065 (audit N-4): the Notes filter box and Find anything take the same `is:` words.

The Guide lists is:favourite, pinned, private, linked, untagged, untitled, draft and review for the filter box; the main search
read only the index row's flags, so `is:untagged` was "No filter called" and `is:private` matched nothing without a word.
`frontend/js/notes-list.js` `NOTE_FLAGS` is the other parser's table: this file keeps the two in step.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.search import query as search_query

ROOT = Path(__file__).resolve().parents[1]


def _ids(client, q: str) -> tuple[set[int], list[str]]:
    found = client.get("/search", params={"q": q, "kind": "note"}).json()
    return {hit["id"] for hit in found["hits"]}, found["notices"]


def _note(client, content: str, **extra) -> int:
    return client.post("/entries", json={"content": content, "defer_filing": True, **extra}).json()["id"]


def test_every_word_the_notes_filter_takes_is_a_word_the_search_takes():
    js = (ROOT / "frontend/js/notes-list.js").read_text(encoding="utf-8")
    words = re.search(r'const NOTE_FLAGS = "([^"]+)"', js).group(1).split()
    known = {*search_query.IS_VALUES, *search_query.IS_DERIVED, *search_query._VALUE_ALIASES["is"]}  # noqa: SLF001
    assert [word for word in words if word not in known] == []


def test_the_derived_is_words_answer_from_the_notes_themselves(client):
    plain = _note(client, "garden plain note with no tags")
    tagged = _note(client, "garden tagged note", tags=["plants"])
    assert _ids(client, "garden is:untagged") == ({plain}, [])
    assert tagged not in _ids(client, "garden is:untagged")[0]
    drafted = _note(client, "garden draft note", is_draft=True)
    assert _ids(client, "garden is:drafts")[0] == {drafted}
    other = _note(client, "garden other note")
    linked = client.post(f"/entries/{plain}/links", json={"target_id": other})
    assert linked.status_code < 300
    assert _ids(client, "garden is:linked")[0] == {plain, other}
    # Filed by hand, a note is not waiting for review; one nobody settled is.
    settled = _note(client, "garden settled note", category="Cooking")
    assert settled not in _ids(client, "garden is:review")[0]
    assert plain in _ids(client, "garden is:review")[0]


def test_private_is_said_not_silently_empty(client):
    _note(client, "garden note")
    ids, notices = _ids(client, "garden is:private")
    assert ids == set()
    assert any("Private notes" in notice for notice in notices)


def test_favourite_finds_a_note_pinned_after_the_index_was_built(client):
    first = _note(client, "garden one")
    _note(client, "garden two")
    assert len(_ids(client, "garden")[0]) == 2
    client.put(f"/entries/{first}", json={"pinned": True})
    assert _ids(client, "is:favourite")[0] == {first}
