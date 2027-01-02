"""Restore all in the Bin (L-general-10606): it had Empty the bin and a tick at a time, listed 200 of 900 notes, and a
search there looked at those 200 only."""

from __future__ import annotations

import pytest

from tessellate.core.database import BinnedReading, Entry

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c020000000b4944415478da6364f80f00010501012718e3660000000049454e44ae426082"
)


def _ok(response) -> dict:
    assert response.status_code in (200, 201), response.text
    return response.json()


def _note(client, words: str) -> int:
    return _ok(client.post("/entries", json={"content": words}))["id"]


def _bin(client, q: str = "") -> list[dict]:
    return [i for i in _ok(client.get("/library", params={"q": q}))["items"] if i["kind"] == "archived"]


def _held(client) -> int:
    return _ok(client.get("/library"))["counts"].get("archived", 0)


@pytest.fixture()
def full(client) -> dict:
    """One of every kind in the bin: a page with a sub-page, and a file on a binned note and one on a live note."""
    note, live = _note(client, "Zinnia bed by the gate"), _note(client, "Seed orders")
    page = _ok(client.post("/documents", json={"title": "Border plan", "content": "Tall at the back"}))["id"]
    under = _ok(client.post("/documents", json={"title": "Spring", "content": "Bulbs", "parent_id": page}))["id"]
    media = _ok(client.post("/media/upload", files={"file": ("bed.png", PNG, "image/png")}))
    kept = _ok(client.post(f"/entries/{live}/files", files={"file": ("order.txt", b"six packets", "text/plain")}))
    goal = _ok(client.post("/goals", json={"title": "Finish the border"}))["id"]
    contact = _ok(client.post("/contacts", json={"name": "Zinnia Grower"}))["id"]
    mark = _ok(client.post("/bookmarks", json={"url": "https://example.org/seeds", "title": "Seeds"}))["id"]
    attached = _ok(client.get(f"/entries/{live}"))["attachments"][-1]["id"] if "attachments" not in kept else kept["attachments"][-1]["id"]
    for path in (f"/entries/{note}", f"/documents/{page}", f"/media/{media['id']}", f"/files/{attached}", f"/goals/{goal}",
                 f"/contacts/{contact}", f"/bookmarks/{mark}"):
        _ok(client.delete(path))
    return {"note": note, "page": page, "under": under, "live": live, "file": attached}


def test_one_press_brings_everything_back(client, full):
    assert _held(client) == 8
    answer = _ok(client.post("/bin/restore-all"))
    assert (answer["count"], answer["left"], answer["readings"]) == (8, 0, 0)
    assert _held(client) == 0 and _bin(client) == []
    assert client.get(f"/entries/{full['note']}").status_code == 200
    assert client.get(f"/documents/{full['under']}").status_code == 200
    assert client.get(f"/files/{full['file']}").content == b"six packets"


def test_undo_fills_the_bin_again_and_redo_empties_it(client, full):
    moved = _ok(client.post("/bin/restore-all"))["moved"]
    again = _ok(client.post("/bin/fill", json=moved))
    assert again["count"] == 8 and _held(client) == 8
    assert _ok(client.post("/bin/restore-all", json=again["moved"]))["count"] == 8
    assert _held(client) == 0


def test_undo_leaves_what_was_not_in_the_bin(client, full):
    moved = _ok(client.post("/bin/restore-all"))["moved"]
    other = _note(client, "Written after")
    _ok(client.post("/bin/fill", json=moved))
    assert client.get(f"/entries/{other}").status_code == 200


def test_a_page_restored_after_the_undo_still_brings_its_sub_page(client, session, full):
    moved = _ok(client.post("/bin/restore-all"))["moved"]
    moved["rows"]["document"].sort(reverse=True)  # the sub-page first
    _ok(client.post("/bin/fill", json=moved))
    _ok(client.post(f"/bin/document/{full['page']}/restore"))
    assert client.get(f"/documents/{full['under']}").status_code == 200


def test_a_reading_stays_and_is_counted(client, session):
    note = _note(client, "Scan")
    _ok(client.delete(f"/entries/{note}"))
    session.add(BinnedReading(kind="upload", source_id=1, field="page", page=0, text="old words", label="scan.pdf"))
    session.commit()
    answer = _ok(client.post("/bin/restore-all"))
    assert (answer["count"], answer["left"], answer["readings"]) == (1, 0, 1)
    assert [i["subtype"] for i in _bin(client)] == ["reading"]


def test_an_empty_bin_is_not_an_error(client):
    assert _ok(client.post("/bin/restore-all"))["count"] == 0


def test_a_search_reaches_the_ones_past_the_page(client, monkeypatch):
    from tessellate.api import routes_library

    monkeypatch.setattr(routes_library, "PER_KIND_LIMIT", 2)
    ids = [_note(client, f"Quince {word}") for word in ("jam", "jelly", "tart", "pie")]
    _ok(client.post("/entries/bin-many", json={"ids": ids}))
    assert len(_bin(client)) == 2
    assert [i["title"] for i in _bin(client, "Quince jam")] == ["Quince jam"]
    assert _bin(client, "damson") == []


def test_the_bin_lists_the_last_deleted_first_and_dates_it_by_that(client):
    old, new = _note(client, "Old"), _note(client, "New")
    _ok(client.delete(f"/entries/{new}"))
    _ok(client.delete(f"/entries/{old}"))
    listed = _bin(client)
    assert [i["title"] for i in listed] == ["Old", "New"]
    assert listed[0]["updated_at"] >= listed[1]["updated_at"]


def test_a_private_note_in_the_bin_is_there_without_its_words(client, session):
    """Left out, it could not be brought back once the Undo had gone, and Empty the bin took it uncounted."""
    note = _note(client, "Bank words")
    row = session.get(Entry, note)
    row.is_private, row.is_deleted = True, True
    session.commit()
    [item] = _bin(client)
    assert item["title"] == "Private note" and item["private"] and "Bank" not in str(item)
    assert _held(client) == 1 and _bin(client, "Bank") == []


