"""Once locked, a private note's words are nowhere but its own ciphertext.

The other private-note tests each hold one surface. This one uses a notebook
the way a person does (write, tag, attach, ask, search, comment, share a space),
makes what it wrote private *afterwards*, which is when a copy made while the
note was ordinary is left behind, locks, and then looks everywhere: every GET
the app serves, in each space, and every file in the data folder. The database
is left to `test_private_note_files_643.py` and its neighbours, and backups made
before the note was private keep it by design.

Every word written into something private starts with `zqx`, so a leak names the
field it came from.
"""

from __future__ import annotations

import logging
import re

import pytest

from tests._frozen_clock import freeze_reminder_clock
from tests.test_every_route_is_locked import _routes
from tests.test_private_spaces_round2 import _in, _signed_in
from tests.test_vault_read_surfaces import CANNOT_RETURN_NOTES, STREAMS

from tessellate.core import deps, spacelock, vault

CANARY = re.compile(rb"zqx[a-z]+")
#: The word every private text also holds, so a query can match one without naming a canary.
SHARED = "harbour"
#: The page's own files, not the notebook's.
STATIC = ("/static/", "/css/", "/js/", "/assets/", "/icons/", "/fonts/")
#: A real 1x1 PNG: the upload route reads what it is given.
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360606060000000050001a5f64540"
    "0000000049454e44ae426082"
)


def _ok(response):
    assert response.status_code in (200, 201), (str(response.request.url), response.text[:300])
    return response


def _note_used_then_sealed(client) -> int:
    """A note that was ordinary while the app worked on it."""
    text = (
        f"# zqxtitle {SHARED}\n\nzqxbody {SHARED} rang Zqxperson Wells on 4 August 2026. https://zqxsite.example.com/a\n\n"
        f"- [ ] buy the zqxtask {SHARED}\n\nWhy is the zqxquestion {SHARED} shut?\n\nI promised Zqxmum the zqxpromise {SHARED}."
    )
    note = _ok(client.post("/entries", json={"content": text, "tags": ["zqxtag"]})).json()["id"]
    other = _ok(client.post("/entries", json={"content": f"# Bakery plan\n\nThe {SHARED} bakery opens in June."})).json()["id"]
    _ok(client.post(f"/entries/{note}/files", files={"file": ("zqxfile.txt", f"zqxfiletext {SHARED}".encode(), "text/plain")}))
    _ok(client.post(f"/entries/{other}/links", json={"target_id": note, "reason": f"zqxreason {SHARED}"}))
    _ok(client.put(f"/entries/{note}", json={"content": f"{text}\n\nzqxedit {SHARED}"}))
    _ok(client.post("/chat", json={"question": f"What did I write about the {SHARED}?"}))
    for path in ("/search", "/timeline", "/library", "/graph", "/insights/stats"):
        _ok(client.get(path, params={"q": SHARED}))
    _ok(client.post(f"/entries/{note}/privacy", json={"private": True}))
    return note


def _space_used_then_sealed(client) -> tuple[str, dict[str, int]]:
    """A space that was ordinary while things were made in it."""
    space = _ok(client.post("/spaces", json={"name": "Den"})).json()["id"]
    here = _in(space)

    def made(path: str, **body) -> dict:
        return _ok(client.post(path, json=body, headers=here)).json()

    ids = {
        "reminder_id": made("/reminders", text=f"zqxreminder {SHARED}", due_at="2026-12-01T09:00:00")["id"],
        "bookmark_id": made("/bookmarks", url="https://example.com/zqxurl", title=f"zqxbookmark {SHARED}")["id"],
        "document_id": made("/documents", title=f"zqxdoctitle {SHARED}", content=f"# zqxheading\n\nzqxdoc {SHARED}")["id"],
        "board_id": made("/whiteboard/boards", name=f"zqxboard {SHARED}")["id"],
        "conversation_id": made("/conversations", question=f"zqxasked {SHARED}?", answer=f"zqxanswer {SHARED}")["id"],
        "contact_id": made("/contacts", name="Zqxcontact Wells", description=f"zqxabout {SHARED}")["id"],
        "recording_id": made("/recordings", title=f"zqxrecording {SHARED}", mime="audio/webm")["id"],
        "space_entry_id": made("/entries", content=f"# zqxspacenote {SHARED}\n\nzqxspacebody {SHARED}", tags=["zqxspacetag"])["id"],
    }
    made(
        "/whiteboard/objects", board_id=ids["board_id"], kind="text", x=0, y=0, width=40, height=40,
        data={"content": f"zqxsticky {SHARED}"},
    )
    made(f"/contacts/{ids['contact_id']}/interactions", text=f"zqxcall {SHARED}")
    _ok(client.post("/media/upload", files={"file": ("zqxupload.png", PNG, "image/png")}, headers=here))
    for path in ("/library", "/documents/contents", "/whiteboard/boards", "/timeline"):
        _ok(client.get(path, headers=here))
    _ok(client.put(f"/spaces/{space}/private", json={"private": True}))
    return space, ids


@pytest.fixture()
def used_then_locked(ai_client, monkeypatch, caplog):
    """(client, the ids to ask each route for, the private space) with every lock on."""
    freeze_reminder_clock(monkeypatch)
    caplog.set_level(logging.DEBUG)
    client = _signed_in(ai_client)
    note = _note_used_then_sealed(client)
    first = _ok(
        client.post("/entries", json={"content": f"# zqxfirst {SHARED}\n\nzqxsealed {SHARED}", "tags": ["zqxftag"], "private": True})
    ).json()["id"]
    space, ids = _space_used_then_sealed(client)
    _ok(client.post("/private-spaces/lock"))
    vault.close()
    yield client, sorted({note, first, *ids.values()}), space
    spacelock.close_all()


def _canaries(data: bytes) -> set[str]:
    return {word.decode() for word in CANARY.findall(data.lower())}


def test_no_get_returns_a_word_of_it_and_no_file_keeps_one(used_then_locked, caplog):
    client, ids, space = used_then_locked
    leaks: dict[str, set[str]] = {}
    walked = 0
    params = {"q": SHARED, "query": SHARED, "text": SHARED, "seconds": 0}
    for method, path in _routes(client.app):
        if method != "GET" or path in STREAMS or path in CANNOT_RETURN_NOTES or path.startswith(STATIC):
            continue
        walked += 1
        for row_id in ids if "{" in path else ids[:1]:
            url = re.sub(r"\{(\w+)(?::\w+)?\}", lambda m: str(row_id) if "id" in m[1] else "x", path)
            for headers in ({}, _in("all"), _in(space)):
                found = _canaries(client.get(url, params=params, headers=headers).content)
                if found:
                    leaks.setdefault(f"GET {path}", set()).update(found)
    assert walked > 200, "the walk found too few routes to mean anything"

    data_dir = deps.get_config().data_dir
    files = [f for f in data_dir.rglob("*") if f.is_file() and not f.name.startswith("tessellate.db") and "backups" not in f.parts]
    assert files, "the data folder is empty"
    for file in files:
        found = _canaries(file.read_bytes()) | _canaries(file.name.encode())
        if found:
            leaks.setdefault(f"file {file.relative_to(data_dir)}", set()).update(found)
    said = _canaries("\n".join(r.getMessage() for r in caplog.records if r.name.startswith("tessellate")).encode())
    if said:
        leaks["the app's log"] = said
    assert not leaks, leaks


def test_the_words_are_there_to_be_found_while_it_is_open(ai_client, monkeypatch):
    """The walk above proves nothing if its words never reach a GET: unlocked, they do."""
    freeze_reminder_clock(monkeypatch)
    client = _signed_in(ai_client)
    note = _note_used_then_sealed(client)
    space, _ids = _space_used_then_sealed(client)
    seen = _canaries(client.get(f"/entries/{note}").content)
    assert {"zqxtitle", "zqxbody", "zqxedit", "zqxfile", "zqxtag"} <= seen
    assert {"zqxreminder"} <= _canaries(client.get("/reminders", headers=_in(space)).content)
    spacelock.close_all()
