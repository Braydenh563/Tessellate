"""What a tool call's audit row may say (L-general-646).

The row used to carry `<tool> <the arguments as JSON, first 200 characters>`: an `edit_note` or `create_note` put the
note's new text in a clear column that `_encrypt_history` never reaches, so the words outlived the note's privacy and
reached `/audit/export.csv` and every backup. A call that touches a private note, or a note in a private space, now
logs the tool's name only; every call records which notes it touched (ids, not words) in the row's payload, so sealing a
note later can find and scrub the rows made before it was sealed (`manager_private.scrub_tool_details`).
"""

from __future__ import annotations

import json
import re

from sqlalchemy.orm import Session

#: Arguments that name a note, or several.
_NOTE_ARGUMENTS = ("note_id", "note_ids", "ids", "other_note_id", "other_note_ids")

#: What the row says in place of the arguments for a private note.
SEALED_DETAIL = "(private note)"


def _collect(value: object, into: set[int]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, int):
        into.add(value)
    elif isinstance(value, str) and value.strip().isdigit():
        into.add(int(value))
    elif isinstance(value, (list, tuple)):
        for item in value:
            _collect(item, into)


def touched_note_ids(name: str, arguments: dict | None, result: object) -> list[int]:
    """The notes this call named, or made: the ids in its arguments and, for a note tool, in what it handed back."""
    found: set[int] = set()
    for key in _NOTE_ARGUMENTS:
        _collect((arguments or {}).get(key), found)
    if isinstance(result, dict) and "note" in name:
        _collect(result.get("id"), found)
        undo = result.get("undo")
        if isinstance(undo, dict) and isinstance(undo.get("arguments"), dict):
            for key in _NOTE_ARGUMENTS:
                _collect(undo["arguments"].get(key), found)
    return sorted(found)


_SECRET_KEY = re.compile(r"token|passw|secret|api_?key|credential|private_?key|auth", re.I)
_SECRET_VALUE = re.compile(r"^(sk-|ghp_|hf_|xox|AKIA|eyJ)\S{12,}$|^[A-Za-z0-9+/_=-]{32,}$")
#: Longer text is cut; the row keeps its length so a reader knows how much there was.
_CUT = 60


def mask_arguments(value: object, key: str = "") -> object:
    """The arguments as the audit row may keep them: secrets masked, long text cut with its length shown."""
    if isinstance(value, dict):
        return {k: mask_arguments(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [mask_arguments(v, key) for v in value]
    if isinstance(value, str):
        if (_SECRET_KEY.search(key) and value) or _SECRET_VALUE.match(value.strip()):
            return "(masked)"
        if len(value) > _CUT:
            return f"{value[:_CUT]}... ({len(value)} chars)"
    return value
#: The ways a call is made that `audit_detail` appends (`routes_chat_meta`): kept when an old row is scrubbed.
_HOW_SUFFIX = re.compile(r" \((?:card pressed|undo or redo|undo)\)$")


def sealed_detail(detail: str) -> str:
    """An existing row's detail with its arguments taken out: `<tool> (private note)`, and how it was made, if said."""
    how = _HOW_SUFFIX.search(detail or "")
    return f"{(detail or '').split(' ', 1)[0]} {SEALED_DETAIL}{how.group(0) if how else ''}"


def audit_detail(session: Session, name: str, arguments: dict | None, note_ids: list[int], how: str = "") -> str:
    """The row's `detail`: the arguments, unless a private note is among the ones touched."""
    from tessellate.ai.learning import sealed_entry_ids

    suffix = f" ({how})" if how else ""
    if note_ids and sealed_entry_ids(session, note_ids):
        return f"{name} {SEALED_DETAIL}{suffix}"
    return f"{name} {json.dumps(mask_arguments(arguments or {}))[:300]}{suffix}"
