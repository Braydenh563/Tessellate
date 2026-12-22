"""The writing desk's draft is replaced in one place (`setDesk`): text, versions, sources, target and whose words they
are go together. Translate once set the source on its own and left an earlier private draft's versions beside a
readable one, which were then stored in the browser."""

from __future__ import annotations

import json
import re
from pathlib import Path

from tessellate.core import spacelock

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

#: An assignment of one of the desk's five parts outside `setDesk` may only add to it: it never replaces the whole or
#: forgets whose words are there.
ADDS = {
    "draftSources = draftSources.filter((s) => s.id !== source.id);",
    "draftNoteId = entry.id;",
    "draftNoteLabel = clipText(entry.title || notePreviewText(entry.content) || \"a note\", 40);",
    "if (entry.is_private) draftFromNote = entry.id;",
    "draftFromNote ||= point.from;",
    "else draftFromNote ||= desk.from;",
    "if (deskFree) ({ from: draftFromNote, note: draftNoteId, label: draftNoteLabel } = desk);",
    "draftFromNote = said.desk.id || -1;",
}
_WRITE = re.compile(r"\b(?:draft(?:Versions|Sources|NoteId|NoteLabel|FromNote))\s*(?:\|\|=|=(?![=>]))|:\s*draft(?:FromNote|NoteId|NoteLabel)\b[^?]*\}\s*=")


def test_only_set_desk_replaces_the_desks_parts():
    found = []
    for path in sorted(JS.glob("*.js")):
        source = path.read_text(encoding="utf-8")
        source = re.sub(r"^function setDesk\(.*?^\}\n", "", source, flags=re.S | re.M)
        for line in source.splitlines():
            code = line.split("//")[0].strip()
            if _WRITE.search(code) and not code.startswith(("let ", "var ", "const ")) and code not in ADDS:
                found.append(f"{path.name}: {code}")
    assert not found, "replace the desk through setDesk:\n" + "\n".join(found)


def test_a_note_in_a_shut_private_space_seals_the_draft_without_saying_which(client):
    words = "Call the vet Friday about Quillfeather"
    password = "correct horse battery"
    spacelock.close_all()
    client.headers.update({"X-Auth-Token": client.post("/auth/setup", json={"password": password}).json()["token"]})
    space = client.post("/spaces", json={"name": "Locked", "is_private": True}).json()["id"]
    assert client.post("/private-spaces/unlock", json={"secret": password}).status_code == 200
    made = client.post("/entries", json={"content": words}, headers={"X-Workspace-ID": space})
    assert made.status_code in (200, 201), made.text
    client.post("/private-spaces/lock")

    def put(key, **desk):
        here = {"X-Workspace-ID": "default"}
        return client.put("/kept-words", json={"held": {key: json.dumps(desk)}}, headers=here).json()["desk"]

    assert put("desk:check", draft=words) == {"private": True, "held": True, "id": None, "space": True}
    assert "desk:draft" not in client.get("/kept-words").json()["held"], "not handed back while the space is shut"
    #: A later private draft never writes over the one still shut away.
    assert put("desk:draft", draft="something else", fromNote=99) == {"private": True, "held": False, "id": None, "space": False}
    assert client.post("/private-spaces/unlock", json={"secret": password}).status_code == 200
    assert json.loads(client.get("/kept-words").json()["held"]["desk:draft"]) == {"draft": words}
    spacelock.close_all()
