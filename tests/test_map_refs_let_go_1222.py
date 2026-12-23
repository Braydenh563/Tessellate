"""A thing deleted for good leaves its name on the map, not a node that points at nothing (L-general-3331, 2026-12-22)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tessellate.core import deps, file_bin

from tests._clock import SUITE_NOW, pin_clock


def _ok(response) -> dict:
    assert response.status_code in (200, 201), response.text
    return response.json()


def _note(client, words: str = "# Garden plan\nBeds") -> int:
    return _ok(client.post("/entries", json={"content": words}))["id"]


def _note_file(client) -> int:
    note = _note(client, "the plan")
    _ok(client.post(f"/entries/{note}/files", files={"file": ("plan.pdf", b"%PDF-1.4 plan", "application/pdf")}))
    return _ok(client.get(f"/entries/{note}"))["attachments"][0]["id"]


def _document(client) -> int:
    return _ok(client.post("/documents", json={"title": "Bed lengths", "content": "x"}))["id"]


def _bookmark(client) -> int:
    return _ok(client.post("/bookmarks", json={"url": "https://example.org/seeds", "title": "Seeds"}))["id"]


def _node(client, kind: str, ref: int) -> tuple[int, int]:
    board = _ok(client.post("/whiteboard/boards", json={"name": "Year", "type": "map"}))["id"]
    #: The words the app keeps on the node when it is made, which nothing keeps up to date.
    node = _ok(client.post(f"/whiteboard/boards/{board}/nodes", json={"kind": kind, "ref_id": ref, "text": "old words"}))
    return board, node["id"]


def _on_map(client, board: int, node: int) -> tuple[str, str, object]:
    [one] = [n for n in _ok(client.get(f"/whiteboard/boards/{board}/tree"))["roots"] if n["id"] == node]
    return one["kind"], one["text"], one["ref_id"]


CASES = {
    "note": (_note, "/entries/{}", "Garden plan"),
    "document": (_document, "/documents/{}", "Bed lengths"),
    "link": (_bookmark, "/bookmarks/{}", "Seeds"),
}


@pytest.mark.parametrize("kind", sorted(CASES))
def test_it_stays_a_reference_in_the_bin_and_is_a_topic_of_its_name_after(client, kind):
    make, path, name = CASES[kind]
    ref = make(client)
    board, node = _node(client, kind, ref)
    _ok(client.delete(path.format(ref)))
    assert _on_map(client, board, node)[::2] == (kind, ref)
    _ok(client.delete(path.format(ref) + "/purge"))
    assert _on_map(client, board, node) == ("topic", name, None)


def test_a_private_notes_words_do_not_stay_on_the_map(client, session, unlocked_vault):
    ref = _note(client)
    board, node = _node(client, "note", ref)
    _ok(client.post(f"/entries/{ref}/privacy", json={"private": True}))
    _ok(client.delete(f"/entries/{ref}"))
    _ok(client.delete(f"/entries/{ref}/purge"))
    assert _on_map(client, board, node) == ("topic", "Private note", None)


@pytest.mark.parametrize("how", ["one", "empty", "expired"])
def test_a_file_deleted_for_good(client, session, how):
    ref = _note_file(client)
    board, node = _node(client, "file", ref)
    _ok(client.delete(f"/files/{ref}"))
    assert _on_map(client, board, node)[0] == "file"
    data_dir = deps.get_config().data_dir
    if how == "one":
        token = next(i["id"] for i in _ok(client.get("/library"))["items"] if i["kind"] == "archived")
        _ok(client.delete(f"/file-bin/{token}"))
    elif how == "empty":
        _ok(client.post("/recycle-bin/empty"))
    else:
        with pytest.MonkeyPatch.context() as patch:
            pin_clock(patch, SUITE_NOW + timedelta(days=40000))
            assert file_bin.purge_expired(session, data_dir, 30) == 1
    assert _on_map(client, board, node) == ("topic", "plan.pdf", None)


def test_a_purged_notes_file_goes_with_it(client):
    ref = _note_file(client)
    board, node = _node(client, "file", ref)
    note = _ok(client.get("/entries"))
    note = (note if isinstance(note, list) else note["items"])[0]["id"]
    _ok(client.delete(f"/entries/{note}"))
    _ok(client.delete(f"/entries/{note}/purge"))
    assert _on_map(client, board, node) == ("topic", "plan.pdf", None)
