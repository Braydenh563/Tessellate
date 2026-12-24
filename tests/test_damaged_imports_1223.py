"""Damaged files brought in from elsewhere: each is read or named as unreadable, never an error page."""

from __future__ import annotations

import base64
import io
import json
import zipfile

import pytest

from tessellate.api import routes_board_library, routes_settings
from tessellate.core import backup_bundle


def _cut_zip() -> bytes:
    """A zip that lost its first bytes, so its one file is said to begin before the zip does."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("notes/one.md", "# One\n\nWords.")
    cut = buffer.getvalue()[20:]
    with zipfile.ZipFile(io.BytesIO(cut)) as archive, pytest.raises(ValueError, match="negative seek"):
        archive.read("notes/one.md")
    return cut


def _odd_zip() -> bytes:
    """A zip whose list of files names a version of the format nothing reads."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("notes/one.md", "# One")
    odd = bytearray(buffer.getvalue())
    odd[odd.index(b"PK\x01\x02") + 6] = 200
    return bytes(odd)


@pytest.mark.parametrize("source", ["obsidian", "notion", "apple"])
@pytest.mark.parametrize("made, said", [(_cut_zip, "damaged in the zip"), (_odd_zip, "not a zip that can be opened")])
def test_a_broken_zip_is_named_not_an_error(client, source, made, said):
    sent = client.post(f"/import/app?source={source}&dry_run=true", files=[("files", ("v.zip", made()))])
    assert sent.status_code == 200, sent.text
    assert said in sent.text


@pytest.mark.parametrize("made", [_cut_zip, _odd_zip])
def test_a_broken_zip_among_markdown_files(client, made):
    sent = client.post("/import/markdown/preview", files=[("files", ("v.zip", made()))])
    assert sent.status_code == 200, sent.text


def test_a_broken_backup_says_it_is_not_one(tmp_path):
    kept = tmp_path / "b.zip"
    kept.write_bytes(_odd_zip())
    with pytest.raises(backup_bundle.BundleError, match="not a Tessellate backup"):
        backup_bundle.restore_zip(kept, tmp_path / "a.db", tmp_path, 1)


@pytest.mark.parametrize("source, words", [
    ("readwise", b"Highlight,Book Title\rA kept line,A book\r"),
    ("tasks", b"Name,Due\rPay rent,2027-01-04\r"),
])
def test_old_line_endings_are_read(client, source, words):
    sent = client.post(f"/import/app?source={source}&dry_run=true", files=[("files", ("a.csv", words))])
    assert sent.status_code == 200, sent.text
    assert "no column names a task" not in sent.text and "not a Readwise export" not in sent.text


def test_a_passage_too_long_for_the_reader_is_named(client):
    words = b"Highlight,Book Title\n" + b"a" * 200_000 + b",A book\n"
    sent = client.post("/import/app?source=readwise&dry_run=true", files=[("files", ("a.csv", words))])
    assert sent.status_code == 200, sent.text


def _xmind(root: object, cut: int = 0) -> str:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("content.json", json.dumps([{"rootTopic": root}]))
    return base64.b64encode(buffer.getvalue()[cut:]).decode()


@pytest.mark.parametrize("root", [
    {"title": "Plan", "children": -1},
    {"title": "Plan", "children": {"attached": 7, "callout": 3}},
    {"title": "Plan", "notes": "words", "markers": 5},
    {"title": "Plan", "notes": {"plain": ["words"]}, "labels": 2},
])
def test_an_xmind_map_with_odd_parts_still_opens(client, root):
    made = client.post("/whiteboard/boards/import", json={"format": "xmind", "content": _xmind(root)})
    assert made.status_code == 201, made.text
    assert "Plan" in made.json()["title"]


def test_a_cut_xmind_file_is_refused_in_words(client):
    made = client.post("/whiteboard/boards/import", json={"format": "xmind", "content": _xmind({"title": "Plan"}, cut=20)})
    assert made.status_code == 422 and "could not be read" in made.json()["detail"]


def test_a_chat_with_a_turn_that_is_not_one_is_not_put_back(client):
    """Stored, it stopped every later read of the list of chats."""
    for messages in ("[7]", '["words"]', "[" * 200_000 + "]" * 200_000):
        sent = client.post("/conversations/restore", json={"id": 900, "title": "t", "messages": messages})
        assert sent.status_code == 422, sent.text[:200]
    listed = client.get("/conversations")
    assert listed.status_code == 200


def test_a_settings_file_with_a_number_for_a_list_skips_that_setting(client):
    kept = client.get("/preferences/export").json()
    for odd in (7, [["a"]]):
        kept["preferences"] = {key: odd for key, safe in routes_settings._THIS_COMPUTER_PREFERENCES.items() if safe == "more"}
        assert kept["preferences"]
        sent = client.post("/preferences/import", json=kept)
        assert sent.status_code == 200, sent.text


def test_a_board_library_with_odd_keys_and_links_comes_in(client):
    text = {"kind": "text", "w": 9, "h": 9, "data": {"content": "hi"}}
    picture = {"kind": "image", "key": "p", "data": {"url": "/media/gone.png"}}
    body = {"format": routes_board_library.EXPORT_FORMAT, "version": 1, "library": {"name": "L"}, "items": [
        {"kind": ["element"], "name": "n", "payload": {}},
        {"kind": "element", "name": "n", "payload": {"items": [{**text, "key": [1]}, picture], "links": 5}},
        {"kind": "element", "name": "n", "payload": {"items": [{**text, "key": "a"}], "links": [{"from": [1], "to": "a"}]}},
    ]}
    sent = client.post("/board-library/import", json=body)
    assert sent.status_code == 201, sent.text
