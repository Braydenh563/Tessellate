"""Renaming a picture, a file or a recording offers to mend the `![[name]]` that shows it (L-general-3329, 2026-12-22)."""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR

NODE = shutil.which("node")


def _ok(response) -> dict:
    assert response.status_code in (200, 201), response.text
    return response.json()


def _note(client, words: str) -> int:
    return _ok(client.post("/entries", json={"content": words}))["id"]


def _document(client, words: str) -> int:
    return _ok(client.post("/documents", json={"title": "Sheet", "content": words}))["id"]


def _words(client, note: int) -> str:
    return _ok(client.get(f"/entries/{note}"))["content"]


def _file(client, name: str = "plan.pdf") -> int:
    note = _note(client, "holds it")
    _ok(client.post(f"/entries/{note}/files", files={"file": (name, b"%PDF-1.4 plan", "application/pdf")}))
    return _ok(client.get(f"/entries/{note}"))["attachments"][0]["id"]


def _upload(client, name: str = "plan.pdf") -> int:
    _ok(client.post("/media/upload", files={"file": (name, b"%PDF-1.4 plan", "application/pdf")}))
    return _ok(client.get("/media"))[0]["id"]


def _recording(client, title: str = "Sync call") -> int:
    made = _ok(client.post("/recordings", json={"title": title}))["id"]
    return made


FILE = {"file": (_file, "/files/{}", "filename"), "media": (_upload, "/media/{}", "original_name")}


@pytest.mark.parametrize("kind", sorted(FILE))
def test_a_renamed_files_embeds_are_offered_rewritten_and_undone(client, kind):
    make, path, field = FILE[kind]
    row = make(client)
    path = path.format(row)
    before = "See ![[plan.pdf|300]] and ![[plan]], not [[plan]], `![[plan.pdf]]` or ![[plan b]]"
    note, document = _note(client, before), _document(client, "![[Plan.pdf]]")
    _ok(client.put(path, json={field: "beds.pdf"}))
    offer = _ok(client.post(f"{path}/wiki-rename", json={"old": "plan.pdf", "preview": True}))
    assert (offer["old"], offer["new"], offer["notes"], offer["documents"]) == ("plan.pdf", "beds.pdf", 1, 1)
    done = _ok(client.post(f"{path}/wiki-rename", json={"old": "plan.pdf"}))
    assert _words(client, note) == "See ![[beds.pdf|300]] and ![[beds]], not [[plan]], `![[plan.pdf]]` or ![[plan b]]"
    assert _ok(client.get(f"/documents/{document}"))["content"] == "![[beds.pdf]]"
    assert _ok(client.post("/entries/wiki/undo", json={"notes": done["notes"], "documents": done["documents"]}))["restored"] == 2
    assert _words(client, note) == before


def test_a_renamed_recording(client):
    row = _recording(client)
    note = _note(client, "![[Sync call]] and [[sync call|the call]]")
    _ok(client.patch(f"/recordings/{row}", json={"title": "Monday call"}))
    offer = _ok(client.post(f"/recordings/{row}/wiki-rename", json={"old": "Sync call", "preview": True}))
    assert offer["notes"] == 1
    _ok(client.post(f"/recordings/{row}/wiki-rename", json={"old": "Sync call"}))
    assert _words(client, note) == "![[Monday call]] and [[Monday call|the call]]"


def test_a_name_something_else_answers_to_is_left(client):
    row = _file(client)
    _file(client)  # another plan.pdf: the embed shows that one still
    _note(client, "![[plan.pdf]]")
    _ok(client.put(f"/files/{row}", json={"filename": "beds.pdf"}))
    offer = _ok(client.post(f"/files/{row}/wiki-rename", json={"old": "plan.pdf", "preview": True}))
    assert (offer["notes"], offer["documents"]) == (0, 0)


def test_a_short_name_another_thing_has_is_written_whole(client):
    row, _ = _file(client), _document(client, "x")
    note = _note(client, "![[plan]]")
    _ok(client.put(f"/files/{row}", json={"filename": "sheet.pdf"}))
    _ok(client.post(f"/files/{row}/wiki-rename", json={"old": "plan.pdf"}))
    assert _words(client, note) == "![[sheet.pdf]]"


def test_a_name_already_taken_is_not_written(client):
    row, _ = _file(client), _document(client, "x")
    _note(client, "![[plan.pdf]]")
    _ok(client.put(f"/files/{row}", json={"filename": "Sheet"}))
    offer = _ok(client.post(f"/files/{row}/wiki-rename", json={"old": "plan.pdf", "preview": True}))
    assert offer["blocked"] == "taken"
    refused = client.post(f"/files/{row}/wiki-rename", json={"old": "plan.pdf"})
    assert refused.status_code == 422


@pytest.mark.skipif(NODE is None, reason="node is not installed")
@pytest.mark.parametrize(("row", "path"), [({"id": 4, "_isAttachment": True}, "/files/4"), ({"id": 4}, "/media/4")])
def test_the_page_offers_it_after_a_rename_that_worked_and_not_after_one_that_did_not(row, path):
    script = """
    const window = {}, said = []; let refuse = false;
    const pushRequestUndo = () => said.push("undo"), offerWikiRename = (id, saved, base) => said.push([id, saved, base]);
    const toast = () => said.push("toast"), voiceLine = () => "", $ = () => null;
    const apiJson = async (path, options) => { if (refuse) throw new Error("no"); return { ...JSON.parse(options.body), attachments: [{ id: 4, filename: "b.pdf" }] }; };
    """ + (JS_DIR / "media-acts.js").read_text(encoding="utf-8") + """
    (async () => {
      const row = { ...%s, original_name: "a.pdf" };
      await window.mediaActs.rename(row, "b.pdf", () => {});
      refuse = true;
      await window.mediaActs.rename(row, "c.pdf", () => {});
      console.log(JSON.stringify(said));
    })();
    """ % json.dumps(row)
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == ["undo", [None, {"renamed_from": "a.pdf"}, path], "toast"]


def _there(client, space: str, words: str) -> int:
    return _ok(client.post("/entries", json={"content": words}, headers={"X-Workspace-ID": space}))["id"]


@pytest.mark.parametrize("asked_from", ["all", "default"])
def test_a_renamed_pictures_embeds_in_another_space_are_that_spaces_own(client, asked_from):
    other = _ok(client.post("/spaces", json={"name": "Elsewhere"}))["id"]
    row = _upload(client)
    here, there = _note(client, "![[plan.pdf]]"), _there(client, other, "![[plan.pdf]]")
    view = {"X-Workspace-ID": asked_from}
    _ok(client.put(f"/media/{row}", json={"original_name": "beds.pdf"}))
    offer = _ok(client.post(f"/media/{row}/wiki-rename", json={"old": "plan.pdf", "preview": True}, headers=view))
    assert offer["notes"] == 1
    _ok(client.post(f"/media/{row}/wiki-rename", json={"old": "plan.pdf"}, headers=view))
    assert _words(client, here) == "![[beds.pdf]]"
    assert _ok(client.get(f"/entries/{there}", headers={"X-Workspace-ID": other}))["content"] == "![[plan.pdf]]"


def test_a_picture_renamed_in_an_open_private_space_takes_its_embeds_there(client):
    token = _ok(client.post("/auth/setup", json={"password": "testpassword123"}))["token"]
    client.headers.update({"X-Auth-Token": token})
    space = _ok(client.post("/spaces", json={"name": "Vault", "is_private": True}))["id"]
    _ok(client.post("/private-spaces/unlock", json={"secret": "testpassword123"}))
    inside = {"X-Workspace-ID": space}
    _ok(client.post("/media/upload", files={"file": ("plan.pdf", b"%PDF-1.4 plan", "application/pdf")}, headers=inside))
    row = _ok(client.get("/media", headers=inside))[0]["id"]
    note = _there(client, space, "![[plan.pdf]]")
    _ok(client.put(f"/media/{row}", json={"original_name": "beds.pdf"}, headers=inside))
    offer = _ok(client.post(f"/media/{row}/wiki-rename", json={"old": "plan.pdf", "preview": True}, headers=inside))
    assert offer["notes"] == 1 and "blocked" not in offer
    done = _ok(client.post(f"/media/{row}/wiki-rename", json={"old": "plan.pdf"}, headers=inside))
    assert _ok(client.get(f"/entries/{note}", headers=inside))["content"] == "![[beds.pdf]]"
    assert _ok(client.post("/entries/wiki/undo", json={"notes": done["notes"], "documents": []}, headers=inside))["restored"] == 1
    assert _ok(client.get(f"/entries/{note}", headers=inside))["content"] == "![[plan.pdf]]"
