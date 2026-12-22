"""What the person said of a promise goes where the notebook goes: a folder export and back, one space's export and
back, the JSON file, and a backup and its restore. (The app reads no JSON export back in, so that one is only read.)"""

from __future__ import annotations

import io
import zipfile
from datetime import datetime, timezone

import pytest

from tessellate.core.database import PromiseMark
from tessellate.repo import promises as promise_rows
from tessellate.core import vault
from tests._clock import SUITE_NOW, pin_clock

DONE, ASIDE = "I'll send Priya the scope.", "Tom will send the budget."


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    pin_clock(monkeypatch, SUITE_NOW)


def _marked(client, space: str) -> dict:
    """Two promises in one space, one marked done and one set aside; the headers that open it."""
    at = {"X-Workspace-ID": space}
    made = client.post("/entries", json={"content": f"{DONE}\n{ASIDE}"}, headers=at)
    listed = client.get("/promises", headers=at).json()
    done = client.post(f"/promises/{listed['mine'][0]['id']}", json={"state": "done"}, headers=at)
    aside = client.post(f"/promises/{listed['theirs'][0]['id']}", json={"state": "dropped"}, headers=at)
    assert [made.status_code, done.status_code, aside.status_code] == [201, 200, 200]
    return at


def _said(client, at: dict) -> dict:
    """What each promise is said to be in one space."""
    out = {}
    for state in ("open", "settled", "dropped"):
        listed = client.get(f"/promises?state={state}", headers=at).json()
        out |= {p["said"][0]["quote"]: (state, p["mark"]) for p in (*listed["mine"], *listed["theirs"])}
    return out


WANTED = {DONE: ("settled", "done"), ASIDE: ("dropped", "dropped")}


def _space(client, name: str) -> str:
    return client.post("/spaces", json={"name": name}).json()["id"]


def _import(client, data: bytes, at: dict) -> dict:
    files = [("files", ("tessellate-notebook.zip", data, "application/zip"))]
    reply = client.post("/import/app?source=memorymap", files=files, headers=at)
    assert reply.status_code == 201, reply.text
    return reply.json()


@pytest.mark.parametrize("path", ["/export/folder", "/spaces/{space}/export"])
def test_a_folder_and_a_spaces_export_carry_the_word_there_and_back(client, path):
    work = _space(client, "Client work")
    at = _marked(client, work)
    assert _said(client, at) == WANTED
    data = client.get(path.format(space=work), headers=at)
    assert data.status_code == 200, data.text
    other = {"X-Workspace-ID": _space(client, "Elsewhere")}
    assert _import(client, data.content, other)["imported"] == 1
    assert _said(client, other) == WANTED


def test_the_json_file_says_it_beside_the_note(client, session):
    _marked(client, "default")
    entry = client.get("/export/json").json()["entries"][0]
    rows = {row.key: row.state for row in session.query(PromiseMark)}
    assert {one["key"]: one["state"] for one in entry["promise_marks"]} == rows and len(rows) == 2


def test_a_backup_brings_it_back(client, session):
    at = _marked(client, "default")
    sealed = client.post("/backups/bundle", json={"password": "hunter2hunter2"})
    assert sealed.status_code == 200
    for state in ("settled", "dropped"):
        listed = client.get(f"/promises?state={state}").json()
        client.post(f"/promises/{(listed['mine'] + listed['theirs'])[0]['id']}", json={"state": "clear"})
    assert _said(client, at) == {DONE: ("open", None), ASIDE: ("open", None)}
    files = {"file": ("n.mmenc", sealed.content)}
    reply = client.post("/backups/bundle/restore", files=files, data={"password": "hunter2hunter2"})
    assert reply.status_code == 200, reply.text
    assert _said(client, at) == WANTED


def test_a_sealed_notes_marks_stay_out_of_every_file(client, session):
    """A mark is a hash of a sentence, and a hash of a short one can be guessed at."""
    vault.close()
    vault.create(session, "test-passphrase")
    session.commit()
    try:
        _marked(client, "default")
        note = client.get("/entries").json()[0]["id"]
        sealed = client.post(f"/entries/{note}/privacy", json={"private": True})
        assert sealed.status_code == 200, sealed.text
        vault.close()
        said = [client.get("/export/json").text]
        with zipfile.ZipFile(io.BytesIO(client.get("/export/folder").content)) as folder:
            said += [folder.read(name).decode("utf-8", "replace") for name in folder.namelist()]
        keys = [row.key for row in session.query(PromiseMark)]
        assert len(keys) == 2 and not [key for key in keys if key in "".join(said)]
    finally:
        vault.close()


def test_a_folder_somebody_edited_brings_in_only_what_is_a_mark(client, session):
    note = client.post("/entries", json={"content": DONE}).json()["id"]
    good = {"key": "abc", "state": "done", "at": "2026-07-01T09:00:00"}
    bad = [None, "done", {}, {**good, "key": "x" * 99}, {**good, "state": "maybe"}, {**good, "at": "soon"}, {**good, "key": None}]
    for marks in (None, "text", {"key": "a"}, [good, *bad]):
        promise_rows.take_in(session, note, marks)
    assert [(row.key, row.state, row.at) for row in session.query(PromiseMark)] == [("abc", "done", datetime(2026, 7, 1, 9, tzinfo=timezone.utc))]
