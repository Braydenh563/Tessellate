"""Source text: a lint over every writer of the desk's parts; no run of the page can show that there is no other one.

The writing desk's draft is replaced in one place (`setDesk`): text, versions, sources, target and whose words they
are go together. Translate once set the source on its own and left an earlier private draft's versions beside a
readable one, which were then stored in the browser."""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

#: An assignment of one of the desk's six parts outside `setDesk` may only add to it: it never replaces the whole or
#: forgets whose words are there.
ADDS = {
    "draftSources = draftSources.filter((s) => s.id !== source.id);",
    "draftNoteId = entry.id;",
    "draftNoteHash = entry.content_hash;",
    "draftNoteHash = now.content_hash;",
    "draftNoteLabel = clipText(entry.title || notePreviewText(entry.content) || \"a note\", 40);",
    "if (entry.is_private) draftFromNote = entry.id;",
    "draftFromNote ||= point.from;",
    "else draftFromNote ||= desk.from;",
    'if (id.startsWith("draft-") && rest["@desk-from"]) draftFromNote ||= JSON.parse(rest["@desk-from"]).from;',
    "if (deskFree) ({ from: draftFromNote, note: draftNoteId, label: draftNoteLabel, hash: draftNoteHash = null } = desk);",
}
_WRITE = re.compile(r"\b(?:draft(?:Versions|Sources|NoteId|NoteLabel|NoteHash|FromNote))\s*(?:\|\|=|=(?![=>]))|:\s*draft(?:FromNote|NoteId|NoteLabel|NoteHash)\b[^?]*\}\s*=")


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

