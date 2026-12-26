"""A deleted picture or file is in the bin, like a note (L-general-4623).

It was kept for the toast's Undo alone: after a reload nothing named it, and
two weeks later it was dropped. Each test is the round trip a person makes.
"""

from __future__ import annotations

import io
import json
from datetime import timedelta

from PIL import Image

from tessellate.api import app as app_module
from tessellate.core import deps, undo_bin

from tests._clock import SUITE_NOW, pin_clock


def _png(colour: str = "red") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (8, 8), colour).save(out, "PNG")
    return out.getvalue()


def _upload(client, name: str = "fern.png", body: bytes | None = None, **kw) -> dict:
    got = client.post("/media/upload", files={"file": (name, body or _png())}, **kw)
    assert got.status_code == 200, got.text
    return got.json()


def _bin(client, **kw) -> list[dict]:
    return [i for i in client.get("/library", **kw).json()["items"] if i["kind"] == "archived"]


def _note_file(client, name: str = "plan.pdf", body: bytes = b"%PDF-1.4 plan") -> tuple[int, int]:
    note = client.post("/entries", json={"content": "the plan"}).json()["id"]
    got = client.post(f"/entries/{note}/files", files={"file": (name, body, "application/pdf")})
    assert got.status_code in (200, 201), got.text
    return note, client.get(f"/entries/{note}").json()["attachments"][0]["id"]


def test_a_deleted_picture_is_listed_shown_and_comes_back(ai_client):
    pic = _upload(ai_client)
    ai_client.delete(f"/media/{pic['id']}")
    [item] = _bin(ai_client)
    assert (item["subtype"], item["title"], item["source"]) == ("picture", "fern.png", "media")
    assert ai_client.get("/library").json()["counts"]["archived"] == 1
    #: Under `/media`: an `<img>` carries the media cookie, which goes to those paths alone (it was a 401).
    assert item["thumb_url"] == f"/media/binned/{item['id']}"
    assert ai_client.get(f"/media/binned/{item['id']}").content == _png()
    back = ai_client.post("/media/restore", json={"token": item["id"]})
    assert back.status_code == 200, back.text
    assert back.json()["id"] == pic["id"]
    assert ai_client.get(pic["url"]).content == _png()
    assert _bin(ai_client) == []


def test_a_deleted_note_file_is_listed_and_comes_back(ai_client):
    note, file_id = _note_file(ai_client)
    ai_client.delete(f"/files/{file_id}")
    [item] = _bin(ai_client)
    assert (item["subtype"], item["title"], item["source"], item["thumb_url"]) == ("file", "plan.pdf", "attachment", None)
    answer = ai_client.post("/files/restore", json={"token": item["id"]})
    assert answer.status_code == 200
    assert ai_client.get(f"/files/{file_id}").content == b"%PDF-1.4 plan"
    assert ai_client.get(f"/entries/{note}").json()["attachments"][0]["id"] == file_id


def test_a_file_whose_note_is_in_the_bin_says_to_restore_the_note_first(ai_client):
    note, file_id = _note_file(ai_client)
    ai_client.delete(f"/files/{file_id}")
    ai_client.delete(f"/entries/{note}")
    item = next(i for i in _bin(ai_client) if i["subtype"] == "file")
    refused = ai_client.post("/files/restore", json={"token": item["id"]})
    assert refused.status_code == 409 and "Restore the note first" in refused.json()["detail"]
    ai_client.post(f"/entries/{note}/restore")
    answer = ai_client.post("/files/restore", json={"token": item["id"]})
    assert answer.status_code == 200


def test_delete_for_good_and_empty_take_the_files(ai_client):
    first, second = _upload(ai_client, "a.png"), _upload(ai_client, "b.png", _png("blue"))
    ai_client.delete(f"/media/{first['id']}")
    ai_client.delete(f"/media/{second['id']}")
    items = {i["title"]: i for i in _bin(ai_client)}
    answer = ai_client.delete(f"/file-bin/{items['a.png']['id']}")
    assert answer.status_code == 200
    answer = ai_client.delete(f"/file-bin/{items['a.png']['id']}")
    assert answer.status_code == 404
    assert [i["title"] for i in _bin(ai_client)] == ["b.png"]
    answer = ai_client.post("/recycle-bin/empty")
    assert answer.json()["removed"] == 1
    assert _bin(ai_client) == []
    assert not list((deps.get_config().data_dir / undo_bin.FOLDER).glob("*/file-0"))


def test_a_picture_is_kept_as_long_as_a_binned_note_then_cleared(ai_client, monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)
    pic = _upload(ai_client)
    ai_client.delete(f"/media/{pic['id']}")
    days = int(deps.get_config().get_preference("recycle_bin_days", 30))
    pin_clock(monkeypatch, SUITE_NOW + timedelta(days=days - 1))
    app_module._purge_expired_bin_entries()
    other = _upload(ai_client, "b.png", _png("blue"))
    ai_client.delete(f"/media/{other['id']}")  # a stash prunes the old ones
    assert {i["title"] for i in _bin(ai_client)} == {"fern.png", "b.png"}
    pin_clock(monkeypatch, SUITE_NOW + timedelta(days=days + 1))
    app_module._purge_expired_bin_entries()
    assert [i["title"] for i in _bin(ai_client)] == ["b.png"]


def test_files_nothing_uses_go_to_the_bin_too(ai_client):
    pic = _upload(ai_client)
    answer = ai_client.delete("/media/orphans")
    assert answer.json()["deleted"] == 1
    [item] = _bin(ai_client)
    ai_client.post("/media/restore", json={"token": item["id"]})
    assert ai_client.get(pic["url"]).content == _png()


def test_a_restore_that_fails_can_be_tried_again(ai_client, monkeypatch):
    from tessellate.repo import uploads

    pic = _upload(ai_client)
    ai_client.delete(f"/media/{pic['id']}")
    [item] = _bin(ai_client)
    with monkeypatch.context() as patched:
        def broken(*_a, **_k):
            raise OSError("disk full")

        patched.setattr(uploads, "restore_upload", broken)
        answer = ai_client.post("/media/restore", json={"token": item["id"]})
        assert answer.status_code >= 500
    assert [i["id"] for i in _bin(ai_client)] == [item["id"]]
    answer = ai_client.post("/media/restore", json={"token": item["id"]})
    assert answer.status_code == 200
    assert ai_client.get(pic["url"]).content == _png()


def test_a_stash_that_names_a_path_outside_writes_nothing_there(ai_client):
    """The bin travels in a backup, so its words are not trusted."""
    data_dir = deps.get_config().data_dir
    pic = _upload(ai_client)
    ai_client.delete(f"/media/{pic['id']}")
    [item] = _bin(ai_client)
    record = data_dir / undo_bin.FOLDER / item["id"] / "stash.json"
    held = json.loads(record.read_text(encoding="utf-8"))
    held["payload"]["row"]["filename"] = "../outside.png"
    record.write_text(json.dumps(held), encoding="utf-8")
    answer = ai_client.post("/media/restore", json={"token": item["id"]})
    assert answer.status_code == 422
    assert not (data_dir / "outside.png").exists()


def test_another_space_does_not_see_it_and_a_deleted_space_passes_it_on(ai_client):
    space = ai_client.post("/spaces", json={"name": "Garden"}).json()["id"]
    there = {"headers": {"X-Workspace-ID": space}}
    pic = _upload(ai_client, **there)
    answer = ai_client.delete(f"/media/{pic['id']}", **there)
    assert answer.status_code == 200
    home = {"headers": {"X-Workspace-ID": "default"}}
    assert [i["title"] for i in _bin(ai_client, **there)] == ["fern.png"]
    assert _bin(ai_client, **home) == []
    answer = ai_client.delete(f"/spaces/{space}")
    assert answer.status_code == 200
    assert [i["title"] for i in _bin(ai_client, **home)] == ["fern.png"]


def test_a_half_written_stash_does_not_break_the_bin(ai_client):
    folder = deps.get_config().data_dir / undo_bin.FOLDER / ("a" * 32)
    folder.mkdir(parents=True)
    (folder / "stash.json").write_text('{"kind": "med', encoding="utf-8")
    assert _bin(ai_client) == []
